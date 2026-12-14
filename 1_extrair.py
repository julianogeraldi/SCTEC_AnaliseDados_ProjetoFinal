"""
1_extrair.py
------------
Fase 1 - Extração e camada Raw.

1) Download: baixa o .zip do Google Drive (DRIVE_FILE_ID no config.py) para
   a pasta dados/ e extrai os 4 CSVs. Se o download falhar (sem internet,
   link fora do ar), usa a cópia do zip versionada em base/ (partes .001,
   .002, ...), para o pipeline não parar.

2) Carga: lê os 4 CSVs (pasta dados/) em blocos de TAMANHO_BLOCO
linhas e carrega cada um na tabela raw_* correspondente, sem alterar o
conteúdo: todos os valores são gravados como texto, exatamente como estão
no arquivo (vírgula decimal, datas DD/MM/AAAA, zeros à esquerda...).

- Idempotente: cada tabela recebe TRUNCATE antes da carga, então rodar de
  novo não duplica registros.
- Resiliente: cada arquivo é carregado numa transação própria, dentro de um
  try/except. Se um arquivo falhar, a transação é desfeita (inclusive o
  TRUNCATE, que no PostgreSQL é transacional), a tabela volta ao estado
  anterior e os outros arquivos continuam sendo processados.

Pré-requisito: tabelas criadas pela Fase 0 (0_criar_banco.sql).
"""

import csv
import shutil
import sys
import time
import urllib.request
import zipfile
from pathlib import Path
from urllib.error import URLError

from psycopg2 import Error, sql
from psycopg2.extras import execute_values

from banco import conectar
from config import (ARQUIVOS, CSV_ENCODING, CSV_SEPARADOR, DRIVE_FILE_ID,
                    DRIVE_URL_DOWNLOAD, NOME_ZIP, PASTA_BASE, PASTA_DADOS,
                    TAMANHO_BLOCO)

# Linhas enviadas por comando INSERT dentro de cada bloco.
LINHAS_POR_INSERT = 5_000

# Download: tempo máximo sem resposta (s) e tamanho de cada pedaço lido.
TIMEOUT_DOWNLOAD = 60
PEDACO_DOWNLOAD = 1024 * 1024  # 1 MB


# ---------------------------------------------------------------------------
# 1) Download e extração do zip
# ---------------------------------------------------------------------------
def baixar_zip_drive(url, destino):
    """Baixa o arquivo do Google Drive em pedaços (sem carregar tudo na
    memória) e confere se o que chegou é mesmo um zip: quando o link está
    errado ou sem permissão, o Drive devolve uma página HTML."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    temporario = destino.with_suffix(".parcial")

    pedido = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(pedido, timeout=TIMEOUT_DOWNLOAD) as resposta:
        tamanho = int(resposta.headers.get("Content-Length") or 0)
        baixado = 0
        with open(temporario, "wb") as saida:
            while pedaco := resposta.read(PEDACO_DOWNLOAD):
                saida.write(pedaco)
                baixado += len(pedaco)
                if tamanho:
                    print(f"\r  {baixado / 1e6:,.1f} de {tamanho / 1e6:,.1f} MB",
                          end="", flush=True)
        print()

    if not zipfile.is_zipfile(temporario):
        temporario.unlink()
        raise ValueError(
            "o Drive não devolveu um arquivo .zip; confira o DRIVE_FILE_ID e se "
            "o arquivo está compartilhado com 'Qualquer pessoa com o link'"
        )
    temporario.replace(destino)  # só substitui o zip antigo se o novo for válido


def juntar_zip_dividido(pasta_origem, nome_zip, destino):
    """Junta as partes .001, .002, ... da cópia do zip guardada em base/."""
    partes = sorted(pasta_origem.glob(f"{nome_zip}.[0-9][0-9][0-9]"))
    if not partes:
        raise FileNotFoundError(f"nenhuma parte de {nome_zip} em {pasta_origem}")
    destino.parent.mkdir(parents=True, exist_ok=True)
    with open(destino, "wb") as saida:
        for parte in partes:
            with open(parte, "rb") as entrada:
                shutil.copyfileobj(entrada, saida)


def extrair_csvs(caminho_zip, pasta_destino):
    """Extrai do zip só os 4 CSVs esperados, direto em pasta_destino
    (mesmo que no zip estejam dentro de uma subpasta), sobrescrevendo."""
    esperados = {info["csv"] for info in ARQUIVOS.values()}
    with zipfile.ZipFile(caminho_zip) as zf:
        for membro in zf.infolist():
            nome = Path(membro.filename).name
            if nome not in esperados:
                continue
            print(f"  extraindo {nome} ({membro.file_size / 1e6:,.1f} MB)")
            with zf.open(membro) as origem, open(pasta_destino / nome, "wb") as saida:
                shutil.copyfileobj(origem, saida)
            esperados.discard(nome)
    if esperados:
        raise FileNotFoundError(f"faltam no zip: {', '.join(sorted(esperados))}")


def obter_csvs(pasta_dados=PASTA_DADOS):
    """Baixa o zip do Google Drive e extrai os CSVs em pasta_dados.
    Se o download falhar, usa a cópia do zip versionada em base/."""
    pasta_dados = Path(pasta_dados)
    caminho_zip = pasta_dados / NOME_ZIP

    try:
        print(f"Baixando {NOME_ZIP} do Google Drive (id {DRIVE_FILE_ID})...")
        baixar_zip_drive(DRIVE_URL_DOWNLOAD, caminho_zip)
        print("  download concluído")
    except (URLError, OSError, ValueError) as erro:
        print(f"  download falhou: {erro}")
        print(f"  usando a cópia do zip em {PASTA_BASE.name}/")
        juntar_zip_dividido(PASTA_BASE, NOME_ZIP, caminho_zip)

    extrair_csvs(caminho_zip, pasta_dados)


# ---------------------------------------------------------------------------
# 2) Carga dos CSVs na camada Raw
# ---------------------------------------------------------------------------
def colunas_da_tabela(cursor, tabela):
    """Retorna os nomes das colunas da tabela, na ordem em que foram criadas
    (a mesma ordem das colunas do CSV)."""
    cursor.execute(
        """
        SELECT column_name
          FROM information_schema.columns
         WHERE table_schema = 'public' AND table_name = %s
         ORDER BY ordinal_position
        """,
        (tabela,),
    )
    return [coluna for (coluna,) in cursor.fetchall()]


def ler_em_blocos(caminho_csv, qtd_colunas, tamanho_bloco):
    """Gera listas de até 'tamanho_bloco' linhas do CSV (sem o cabeçalho).
    Cada linha é uma tupla de strings, sem nenhuma conversão. Para com erro
    se alguma linha não tiver a quantidade de colunas esperada."""
    with open(caminho_csv, encoding=CSV_ENCODING, newline="") as arquivo:
        leitor = csv.reader(arquivo, delimiter=CSV_SEPARADOR)

        cabecalho = next(leitor, None)
        if cabecalho is None:
            raise ValueError(f"{caminho_csv.name} está vazio")
        if len(cabecalho) != qtd_colunas:
            raise ValueError(
                f"{caminho_csv.name}: cabeçalho tem {len(cabecalho)} colunas, "
                f"a tabela tem {qtd_colunas}"
            )

        bloco = []
        for numero_linha, linha in enumerate(leitor, start=2):
            if len(linha) != qtd_colunas:
                raise ValueError(
                    f"{caminho_csv.name}, linha {numero_linha}: {len(linha)} "
                    f"colunas, esperado {qtd_colunas}"
                )
            bloco.append(tuple(linha))
            if len(bloco) == tamanho_bloco:
                yield bloco
                bloco = []
        if bloco:
            yield bloco


def carregar_tabela_raw(conexao, caminho_csv, tabela):
    """TRUNCATE + carga do CSV na tabela Raw, numa única transação.
    Retorna a quantidade de linhas inseridas."""
    if not caminho_csv.exists():
        raise FileNotFoundError(
            f"{caminho_csv} não encontrado. Rode 'python 1_extrair.py' para baixar o zip."
        )

    with conexao.cursor() as cursor:
        colunas = colunas_da_tabela(cursor, tabela)
        if not colunas:
            raise RuntimeError(
                f"Tabela {tabela} não existe. Rode a Fase 0 (0_criar_banco.sql)."
            )

        cursor.execute(sql.SQL("TRUNCATE TABLE {}").format(sql.Identifier(tabela)))

        comando_insert = sql.SQL("INSERT INTO {} ({}) VALUES %s").format(
            sql.Identifier(tabela),
            sql.SQL(", ").join(map(sql.Identifier, colunas)),
        ).as_string(conexao)

        total = 0
        for bloco in ler_em_blocos(caminho_csv, len(colunas), TAMANHO_BLOCO):
            execute_values(cursor, comando_insert, bloco, page_size=LINHAS_POR_INSERT)
            total += len(bloco)
            print(f"  {tabela}: {total:,} linhas")

    conexao.commit()
    return total


def carregar_camada_raw(pasta_dados=PASTA_DADOS):
    """Carrega os 4 CSVs nas tabelas Raw. Retorna {tabela: linhas}.
    Lança RuntimeError no final se algum arquivo falhar."""
    pasta_dados = Path(pasta_dados)
    carregadas = {}
    falhas = {}

    conexao = conectar()
    try:
        for nome, info in ARQUIVOS.items():
            tabela = info["tabela_raw"]
            caminho_csv = pasta_dados / info["csv"]
            print(f"Carregando {caminho_csv.name} -> {tabela}...")
            inicio = time.perf_counter()
            try:
                total = carregar_tabela_raw(conexao, caminho_csv, tabela)
            except (Error, OSError, ValueError, RuntimeError, csv.Error) as erro:
                conexao.rollback()  # desfaz TRUNCATE + inserts parciais
                falhas[tabela] = str(erro).strip()
                print(f"  ERRO em {nome}: {falhas[tabela]}")
                continue
            carregadas[tabela] = total
            print(f"  OK: {total:,} linhas em {time.perf_counter() - inicio:.1f}s")
    finally:
        conexao.close()

    print("\nResumo da camada Raw:")
    for tabela, total in carregadas.items():
        print(f"  {tabela:<15} {total:>10,} linhas")
    for tabela, erro in falhas.items():
        print(f"  {tabela:<15} FALHOU ({erro})")

    if falhas:
        raise RuntimeError(f"Falha ao carregar: {', '.join(falhas)}")
    return carregadas


def executar_fase1():
    """Download + extração do zip + carga das 4 tabelas Raw."""
    obter_csvs()
    return carregar_camada_raw()


if __name__ == "__main__":
    try:
        executar_fase1()
    except (RuntimeError, OSError, zipfile.BadZipFile) as erro:
        print(f"Fase 1 não concluída: {erro}")
        sys.exit(1)
