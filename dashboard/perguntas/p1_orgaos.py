"""Pergunta 1 - Os 5 órgãos com maior custo total."""

import streamlit as st

from consultas import consultar
from estilo import (abreviar, grafico_barras, inteiro, moeda, moeda_curta,
                    percentual, ver_dados)

TITULO = "1. Os 5 órgãos com maior custo total"
ANCORA = "p1"

# Camada Gold: gold_custo_orgao = silver_viagem JOIN silver_pagamento, por órgão superior
SQL = """
SELECT nome_orgao_superior,
       qtd_viagens,
       custo_total,
       custo_medio_viagem,
       100.0 * custo_total / SUM(custo_total) OVER () AS percentual
  FROM gold_custo_orgao
 ORDER BY custo_total DESC
 LIMIT 10
"""


def renderizar():
    df = consultar(SQL)
    top5 = df.head(5)
    lider = top5.iloc[0]

    col_resposta, col_grafico = st.columns([1, 2.3], gap="large")
    with col_resposta:
        st.metric("1º lugar", abreviar(lider.nome_orgao_superior, 40),
                  f"{moeda_curta(lider.custo_total)} · {percentual(lider.percentual)} do total",
                  delta_color="off")
        st.markdown("\n".join(
            f"{i}. **{r.nome_orgao_superior}**: {moeda_curta(r.custo_total)}"
            for i, r in enumerate(top5.itertuples(), start=1)
        ))
        seguintes = top5.iloc[1:4].custo_total.sum()
        comparacao = "mais" if lider.custo_total > seguintes else "menos"
        st.info(
            f"O 1º lugar gasta {comparacao} que o 2º, 3º e 4º juntos "
            f"({moeda_curta(seguintes)}). O custo médio por viagem dele é "
            f"{moeda(lider.custo_medio_viagem)}."
        )
        st.caption("Custo total = soma de diárias + passagens + outros gastos − devolução "
                   "das viagens do órgão superior.")

    with col_grafico:
        grafico_barras(
            df.assign(orgao=df.nome_orgao_superior.map(abreviar)),
            rotulo="orgao",
            valor="custo_total",
            formatar=moeda_curta,
            titulo="Custo total das viagens por órgão superior (10 maiores)",
            eixo_x="Custo total (R$)",
            eixo_y="Órgão superior",
            destaques=5,
            legenda=("5 maiores custos", "6º ao 10º"),
            detalhes={
                "Viagens": df.qtd_viagens.map(inteiro),
                "Custo médio por viagem": df.custo_medio_viagem.map(moeda),
                "Participação no total": df.percentual.map(percentual),
            },
        )

    ver_dados(df, {"qtd_viagens": inteiro, "custo_total": moeda,
                   "custo_medio_viagem": moeda, "percentual": percentual})
