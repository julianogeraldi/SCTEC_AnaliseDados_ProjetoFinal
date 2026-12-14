"""Pergunta 3 - A viagem de maior duração e seu custo total."""

import streamlit as st

from consultas import consultar
from estilo import (abreviar, grafico_barras, inteiro, moeda, percentual,
                    ver_dados)

TITULO = "3. A viagem de maior duração e seu custo total"
ANCORA = "p3"

# Camada Silver: duracao_dias e valor_total foram calculados na Fase 2.
# Empate de duração é desfeito pelo maior custo.
SQL_MAIS_LONGAS = """
SELECT id_viagem,
       nome_orgao_superior,
       cargo,
       destinos,
       data_inicio,
       data_fim,
       duracao_dias,
       valor_total
  FROM silver_viagem
 ORDER BY duracao_dias DESC, valor_total DESC
 LIMIT 10
"""

SQL_CUSTO_ZERO = """
SELECT COUNT(*) FILTER (WHERE valor_total = 0) AS custo_zero,
       COUNT(*)                                AS total
  FROM silver_viagem
"""


def _data(valor):
    return valor.strftime("%d/%m/%Y")


def renderizar():
    df = consultar(SQL_MAIS_LONGAS)
    zero = consultar(SQL_CUSTO_ZERO).iloc[0]
    lider = df.iloc[0]
    mais_cara = df.loc[df.valor_total.idxmax()]
    sem_custo = int((df.valor_total == 0).sum())

    col_resposta, col_grafico = st.columns([1, 2.3], gap="large")
    with col_resposta:
        st.metric("Maior duração", f"{inteiro(lider.duracao_dias)} dias",
                  f"custo total {moeda(lider.valor_total)}", delta_color="off")
        st.markdown(
            f"**Viagem {lider.id_viagem}**  \n"
            f"{lider.nome_orgao_superior}  \n"
            f"{_data(lider.data_inicio)} a {_data(lider.data_fim)} · destino: {lider.destinos}"
        )
        observacoes = []
        if lider.valor_total == 0:
            observacoes.append(
                f"O custo zero não é erro de conversão: a viagem não tem diárias, passagens "
                f"nem outros gastos registrados, como {inteiro(zero.custo_zero)} viagens "
                f"({percentual(100 * zero.custo_zero / zero.total)} do total)."
            )
        observacoes.append(
            f"Entre as 10 mais longas, {sem_custo} têm custo zero. A mais cara delas é a "
            f"{mais_cara.id_viagem} ({abreviar(mais_cara.nome_orgao_superior, 60)}), com "
            f"{inteiro(mais_cara.duracao_dias)} dias e {moeda(mais_cara.valor_total)}."
        )
        st.info(" ".join(observacoes))

    with col_grafico:
        grafico_barras(
            df.assign(viagem=[f"{r.id_viagem[-8:]} · {abreviar(r.nome_orgao_superior, 36)}"
                              for r in df.itertuples()]),
            rotulo="viagem",
            valor="duracao_dias",
            formatar=lambda v: f"{inteiro(v)} dias",
            titulo="As 10 viagens mais longas do semestre",
            eixo_x="Duração (dias)",
            eixo_y="Viagem (final do id · órgão superior)",
            destaques=1,
            legenda=("Viagem de maior duração", "Demais viagens longas"),
            detalhes={
                "Custo total": df.valor_total.map(moeda),
                "Período": df.data_inicio.map(_data) + " a " + df.data_fim.map(_data),
                "Cargo": df.cargo.fillna("não informado").map(lambda v: abreviar(v, 45)),
            },
        )
        st.caption("Custo total = diárias + passagens + outros gastos − devolução. "
                   "Duração conta o dia de início e o de fim.")

    ver_dados(df, {"duracao_dias": inteiro, "valor_total": moeda,
                   "data_inicio": _data, "data_fim": _data})
