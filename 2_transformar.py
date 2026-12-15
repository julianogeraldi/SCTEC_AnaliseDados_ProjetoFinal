"""
2_transformar.py
----------------
Fase 2 - Transformação e camada Silver.

Copia as 4 tabelas Raw (tudo texto) para as tabelas Silver (tipadas):
- texto -> DECIMAL: "1.272,97" / "1272,97"  -> Decimal("1272.97")
- texto -> DATE:    "25/01/2025"            -> date(2025, 1, 25)
- texto -> INT:     "3"                     -> 3
- texto vazio vira NULL; espaços nas pontas são removidos.

Regras de limpeza / integridade:
- silver_viagem é carregada primeiro (as outras 3 apontam para ela).
- Linhas filhas cujo id_viagem não existe em silver_viagem são descartadas
  (integridade referencial / FOREIGN KEY).
- id_viagem repetido e (id_viagem, sequencia_trecho) repetido são descartados
  (PRIMARY KEY / UNIQUE).
- Linhas que violariam as constraints (campo obrigatório vazio, valor
  negativo, data_fim antes de data_inicio, texto que não é número ou data)
  são descartadas e contadas no resumo, com o motivo.
- Linhas idênticas em pagamento/passagem são MANTIDAS: o CSV não tem um id
  de pagamento, e a soma dessas linhas é o que bate com valor_diarias /
  valor_passagens da viagem, ou seja, são pagamentos legítimos de mesmo valor.

Colunas calculadas (silver_viagem):
- valor_total  = valor_diarias + valor_passagens + valor_outros_gastos
                 - valor_devolucao  (custo líquido da viagem)
- duracao_dias = data_fim - data_inicio + 1  (conta o dia de ida e o de volta)

Idempotente: TRUNCATE ... RESTART IDENTITY nas 4 tabelas Silver antes da carga.
Resiliente: tudo roda numa única transação dentro de try/except; se algo
falhar é feito rollback e a Silver continua como estava.

Pré-requisito: Fase 1 concluída (tabelas Raw carregadas).
"""

import sys
import time
from collections import Counter
from datetime import datetime
from decimal import Decimal, InvalidOperation

from psycopg2 import Error, sql
from psycopg2.extras import DictCursor, execute_values

from banco import conectar
from config import TAMANHO_BLOCO

LINHAS_POR_INSERT = 5_000
CENTAVOS = Decimal("0.01")


class LinhaInvalida(ValueError):
    """Linha que não pode entrar na Silver; a mensagem é o motivo."""


# ---------------------------------------------------------------------------
# Funções de conversão (texto -> tipo)
# ---------------------------------------------------------------------------
def texto_limpo(valor):
    """Remove espaços das pontas; texto vazio vira None (NULL)."""
    if valor is None:
        return None
    valor = valor.strip()
    return valor or None


def texto_para_decimal(valor):
    """'1.272,97' ou '1272,97' -> Decimal('1272.97'). Vazio -> None."""
    valor = texto_limpo(valor)
    if valor is None:
        return None
    normalizado = valor.replace(".", "").replace(",", ".")
    try:
        return Decimal(normalizado).quantize(CENTAVOS)
    except InvalidOperation:
        raise LinhaInvalida(f"valor numérico inválido: {valor!r}") from None


def texto_para_data(valor):
    """'25/01/2025' (DD/MM/AAAA) -> date(2025, 1, 25). Vazio -> None."""
    valor = texto_limpo(valor)
    if valor is None:
        return None
    try:
        return datetime.strptime(valor, "%d/%m/%Y").date()
    except ValueError:
        raise LinhaInvalida(f"data inválida: {valor!r}") from None


def texto_para_inteiro(valor):
    """'3' -> 3. Vazio -> None."""
    valor = texto_limpo(valor)
    if valor is None:
        return None
    try:
        return int(valor)
    except ValueError:
        raise LinhaInvalida(f"inteiro inválido: {valor!r}") from None


# ---------------------------------------------------------------------------
# Validações (espelham as constraints da Silver)
# ---------------------------------------------------------------------------
def obrigatorio(valor, campo):
    """NOT NULL."""
    if valor is None:
        raise LinhaInvalida(f"{campo} vazio")
    return valor


def nao_negativo(valor, campo):
    """CHECK (campo >= 0). NULL é aceito, como no CHECK do SQL."""
    if valor is not None and valor < 0:
        raise LinhaInvalida(f"{campo} negativo")
    return valor


# ---------------------------------------------------------------------------
# Colunas calculadas
# ---------------------------------------------------------------------------
def calcular_valor_total(diarias, passagens, devolucao, outros_gastos):
    """Custo líquido: diárias + passagens + outros gastos - devolução.
    Valores NULL contam como zero; se todos forem NULL, retorna NULL."""
    valores = (diarias, passagens, devolucao, outros_gastos)
    if all(v is None for v in valores):
        return None
    zero = Decimal("0.00")
    return ((diarias or zero) + (passagens or zero) + (outros_gastos or zero)
            - (devolucao or zero))


def calcular_duracao_dias(data_inicio, data_fim):
    """Dias de viagem contando o dia de início e o de fim (mesmo dia = 1)."""
    if data_inicio is None or data_fim is None:
        return None
    if data_fim < data_inicio:
        raise LinhaInvalida("data_fim anterior a data_inicio")
    return (data_fim - data_inicio).days + 1


# ---------------------------------------------------------------------------
# Conversão de cada tabela (linha Raw -> tupla Silver)
# ---------------------------------------------------------------------------
class Transformador:
    """Guarda os ids já carregados para garantir PK, UNIQUE e FK."""

    def __init__(self):
        self.ids_viagem = set()
        self.trechos = set()

    def id_viagem_existente(self, linha):
        """FOREIGN KEY -> silver_viagem(id_viagem)."""
        id_viagem = obrigatorio(texto_limpo(linha["id_viagem"]), "id_viagem")
        if id_viagem not in self.ids_viagem:
            raise LinhaInvalida("id_viagem sem viagem correspondente (FK)")
        return id_viagem

    def viagem(self, linha):
        id_viagem = obrigatorio(texto_limpo(linha["id_viagem"]), "id_viagem")
        if id_viagem in self.ids_viagem:
            raise LinhaInvalida("id_viagem duplicado (PK)")

        data_inicio = texto_para_data(linha["data_inicio"])
        data_fim = texto_para_data(linha["data_fim"])
        diarias = nao_negativo(texto_para_decimal(linha["valor_diarias"]), "valor_diarias")
        passagens = texto_para_decimal(linha["valor_passagens"])
        devolucao = texto_para_decimal(linha["valor_devolucao"])
        outros = texto_para_decimal(linha["valor_outros_gastos"])

        registro = (
            id_viagem,
            texto_limpo(linha["num_proposta"]),
            texto_limpo(linha["situacao"]),
            texto_limpo(linha["viagem_urgente"]),
            texto_limpo(linha["cod_orgao_superior"]),
            obrigatorio(texto_limpo(linha["nome_orgao_superior"]), "nome_orgao_superior"),
            texto_limpo(linha["nome_viajante"]),
            texto_limpo(linha["cargo"]),
            data_inicio,
            data_fim,
            texto_limpo(linha["destinos"]),
            texto_limpo(linha["motivo"]),
            diarias,
            passagens,
            devolucao,
            outros,
            calcular_valor_total(diarias, passagens, devolucao, outros),
            calcular_duracao_dias(data_inicio, data_fim),
        )
        self.ids_viagem.add(id_viagem)
        return registro

    def pagamento(self, linha):
        return (
            self.id_viagem_existente(linha),
            texto_limpo(linha["num_proposta"]),
            texto_limpo(linha["nome_orgao_pagador"]),
            texto_limpo(linha["nome_ug_pagadora"]),
            obrigatorio(texto_limpo(linha["tipo_pagamento"]), "tipo_pagamento"),
            nao_negativo(texto_para_decimal(linha["valor"]), "valor"),
        )

    def passagem(self, linha):
        return (
            self.id_viagem_existente(linha),
            texto_limpo(linha["meio_transporte"]),
            texto_limpo(linha["pais_origem_ida"]),
            texto_limpo(linha["uf_origem_ida"]),
            texto_limpo(linha["cidade_origem_ida"]),
            texto_limpo(linha["pais_destino_ida"]),
            texto_limpo(linha["uf_destino_ida"]),
            texto_limpo(linha["cidade_destino_ida"]),
            nao_negativo(texto_para_decimal(linha["valor_passagem"]), "valor_passagem"),
            nao_negativo(texto_para_decimal(linha["taxa_servico"]), "taxa_servico"),
            texto_para_data(linha["data_emissao"]),
        )

    def trecho(self, linha):
        id_viagem = self.id_viagem_existente(linha)
        sequencia = texto_para_inteiro(linha["sequencia_trecho"])
        chave = (id_viagem, sequencia)
        if sequencia is not None and chave in self.trechos:
            raise LinhaInvalida("(id_viagem, sequencia_trecho) duplicado (UNIQUE)")

        registro = (
            id_viagem,
            sequencia,
            texto_para_data(linha["origem_data"]),
            texto_limpo(linha["origem_uf"]),
            texto_limpo(linha["origem_cidade"]),
            texto_para_data(linha["destino_data"]),
            texto_limpo(linha["destino_uf"]),
            texto_limpo(linha["destino_cidade"]),
            texto_limpo(linha["meio_transporte"]),
            nao_negativo(texto_para_decimal(linha["numero_diarias"]), "numero_diarias"),
        )
        self.trechos.add(chave)
        return registro


# ---------------------------------------------------------------------------
# Mapeamento Raw -> Silver (na ordem de carga: viagem antes das filhas)
#   colunas_raw:    colunas lidas da Raw
#   colunas_silver: colunas gravadas na Silver (mesma ordem da tupla gerada)
# ---------------------------------------------------------------------------
COLUNAS_VIAGEM = [
    "id_viagem", "num_proposta", "situacao", "viagem_urgente",
    "cod_orgao_superior", "nome_orgao_superior", "nome_viajante", "cargo",
    "data_inicio", "data_fim", "destinos", "motivo", "valor_diarias",
    "valor_passagens", "valor_devolucao", "valor_outros_gastos",
]
COLUNAS_PAGAMENTO = [
    "id_viagem", "num_proposta", "nome_orgao_pagador", "nome_ug_pagadora",
    "tipo_pagamento", "valor",
]
COLUNAS_PASSAGEM = [
    "id_viagem", "meio_transporte", "pais_origem_ida", "uf_origem_ida",
    "cidade_origem_ida", "pais_destino_ida", "uf_destino_ida",
    "cidade_destino_ida", "valor_passagem", "taxa_servico", "data_emissao",
]
COLUNAS_TRECHO = [
    "id_viagem", "sequencia_trecho", "origem_data", "origem_uf",
    "origem_cidade", "destino_data", "destino_uf", "destino_cidade",
    "meio_transporte", "numero_diarias",
]

TABELAS = [
    # (raw, silver, colunas_raw, colunas_silver, nome do método conversor)
    ("raw_viagem", "silver_viagem", COLUNAS_VIAGEM,
     COLUNAS_VIAGEM + ["valor_total", "duracao_dias"], "viagem"),
    ("raw_pagamento", "silver_pagamento", COLUNAS_PAGAMENTO, COLUNAS_PAGAMENTO, "pagamento"),
    ("raw_passagem", "silver_passagem", COLUNAS_PASSAGEM, COLUNAS_PASSAGEM, "passagem"),
    ("raw_trecho", "silver_trecho", COLUNAS_TRECHO, COLUNAS_TRECHO, "trecho"),
]


# ---------------------------------------------------------------------------
# Carga
# ---------------------------------------------------------------------------
def transformar_tabela(conexao, raw, silver, colunas_raw, colunas_silver, converter):
    """Lê a Raw em blocos (cursor no servidor), converte e insere na Silver.
    Retorna (linhas inseridas, Counter de descartes por motivo)."""
    comando_select = sql.SQL("SELECT {} FROM {}").format(
        sql.SQL(", ").join(map(sql.Identifier, colunas_raw)), sql.Identifier(raw)
    )
    comando_insert = sql.SQL("INSERT INTO {} ({}) VALUES %s").format(
        sql.Identifier(silver),
        sql.SQL(", ").join(map(sql.Identifier, colunas_silver)),
    ).as_string(conexao)

    inseridas = 0
    descartes = Counter()
    with conexao.cursor(name=f"ler_{raw}", cursor_factory=DictCursor) as leitura, \
            conexao.cursor() as escrita:
        leitura.itersize = TAMANHO_BLOCO
        leitura.execute(comando_select)
        while True:
            linhas = leitura.fetchmany(TAMANHO_BLOCO)
            if not linhas:
                break
            bloco = []
            for linha in linhas:
                try:
                    bloco.append(converter(linha))
                except LinhaInvalida as motivo:
                    descartes[str(motivo)] += 1
            if bloco:
                execute_values(escrita, comando_insert, bloco, page_size=LINHAS_POR_INSERT)
                inseridas += len(bloco)
            print(f"  {silver}: {inseridas:,} linhas")
    return inseridas, descartes


def carregar_camada_silver():
    """Recarrega as 4 tabelas Silver a partir da Raw, numa única transação.
    Retorna {tabela: (inseridas, descartes)}."""
    conexao = conectar()
    transformador = Transformador()
    resultado = {}
    try:
        with conexao.cursor() as cursor:
            cursor.execute(
                "TRUNCATE TABLE silver_trecho, silver_passagem, silver_pagamento, "
                "silver_viagem RESTART IDENTITY"
            )
        for raw, silver, colunas_raw, colunas_silver, metodo in TABELAS:
            print(f"Transformando {raw} -> {silver}...")
            inicio = time.perf_counter()
            inseridas, descartes = transformar_tabela(
                conexao, raw, silver, colunas_raw, colunas_silver,
                getattr(transformador, metodo),
            )
            resultado[silver] = (inseridas, descartes)
            print(f"  OK: {inseridas:,} linhas em {time.perf_counter() - inicio:.1f}s")
        conexao.commit()
    except (Error, LinhaInvalida) as erro:
        conexao.rollback()  # Silver volta ao estado anterior
        raise RuntimeError(f"Erro na transformação, rollback feito: {erro}") from erro
    finally:
        conexao.close()

    print("\nResumo da camada Silver:")
    for silver, (inseridas, descartes) in resultado.items():
        print(f"  {silver:<17} {inseridas:>10,} linhas   descartadas: {sum(descartes.values()):,}")
        for motivo, qtd in descartes.most_common():
            print(f"      - {motivo}: {qtd:,}")
    return resultado


if __name__ == "__main__":
    try:
        carregar_camada_silver()
    except RuntimeError as erro:
        print(f"Fase 2 não concluída: {erro}")
        sys.exit(1)
