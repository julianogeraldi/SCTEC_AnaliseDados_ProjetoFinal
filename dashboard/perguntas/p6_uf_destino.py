"""Pergunta 6 - Qual UF de destino aparece em mais trechos?"""

import streamlit as st

from consultas import consultar
from estilo import grafico_barras, inteiro, percentual, ver_dados

TITULO = "6. Qual UF de destino aparece em mais trechos?"
ANCORA = "p6"

# Camada Silver: um registro por trecho. Trechos sem UF de destino (exterior ou
# sem informação) ficam fora do ranking e são contados à parte.
# "Volta" = trecho cujo destino é a cidade de origem da viagem (origem do 1º trecho).
SQL_UFS = """
WITH origem AS (
    SELECT DISTINCT ON (id_viagem) id_viagem, origem_cidade, origem_uf
      FROM silver_trecho
     ORDER BY id_viagem, sequencia_trecho
)
SELECT t.destino_uf,
       COUNT(*)                                            AS qtd_trechos,
       100.0 * COUNT(*) / SUM(COUNT(*)) OVER ()            AS percentual,
       COUNT(*) FILTER (WHERE t.destino_cidade = o.origem_cidade
                          AND t.destino_uf = o.origem_uf)  AS qtd_volta
  FROM silver_trecho t
  JOIN origem o ON o.id_viagem = t.id_viagem
 WHERE t.destino_uf IS NOT NULL
 GROUP BY t.destino_uf
 ORDER BY qtd_trechos DESC
"""

SQL_SEM_UF = """
SELECT COUNT(*) FILTER (WHERE destino_uf IS NULL) AS sem_uf,
       COUNT(*)                                   AS total
  FROM silver_trecho
"""


def renderizar():
    todas = consultar(SQL_UFS)
    todas = todas.assign(
        qtd_sem_volta=todas.qtd_trechos - todas.qtd_volta,
        pct_volta=100 * todas.qtd_volta / todas.qtd_trechos,
    )
    sem_uf = consultar(SQL_SEM_UF).iloc[0]
    df = todas.head(10)
    lider = df.iloc[0]
    lider_sem_volta = todas.loc[todas.qtd_sem_volta.idxmax()]

    col_resposta, col_grafico = st.columns([1, 2.3], gap="large")
    with col_resposta:
        st.metric("UF com mais trechos", lider.destino_uf,
                  f"{inteiro(lider.qtd_trechos)} trechos · {percentual(lider.percentual)}",
                  delta_color="off")
        st.markdown(f"Entre {inteiro(len(todas))} UFs de destino com trechos no semestre.")

        frases = []
        if len(df) > 1:
            segundo = df.iloc[1]
            frases.append(
                f"{segundo.destino_uf} vem em 2º, com {inteiro(segundo.qtd_trechos)} trechos, "
                f"mas {percentual(segundo.pct_volta)} deles são a volta do servidor para a "
                "cidade de origem."
            )
        if lider_sem_volta.destino_uf == lider.destino_uf:
            frases.append(
                f"Em {lider.destino_uf} a volta para casa é só {percentual(lider.pct_volta)} "
                f"dos trechos: sem ela, a UF continua em 1º, com "
                f"{inteiro(lider.qtd_sem_volta)} trechos."
            )
        else:
            frases.append(
                f"Sem contar a volta para casa, o 1º lugar passa a ser "
                f"{lider_sem_volta.destino_uf}, com {inteiro(lider_sem_volta.qtd_sem_volta)} trechos."
            )
        st.info(" ".join(frases))
        st.caption(
            f"{inteiro(sem_uf.sem_uf)} trechos "
            f"({percentual(100 * sem_uf.sem_uf / sem_uf.total)}) não têm UF de destino "
            "(viagens ao exterior ou sem informação) e ficam fora do ranking."
        )

    with col_grafico:
        grafico_barras(
            df,
            rotulo="destino_uf",
            valor="qtd_trechos",
            formatar=inteiro,
            titulo="As 10 UFs que mais aparecem como destino de trechos",
            eixo_x="Quantidade de trechos",
            eixo_y="UF de destino",
            destaques=1,
            legenda=("UF com mais trechos", "Demais UFs"),
            detalhes={
                "Participação": df.percentual.map(percentual),
                "Volta para a cidade de origem": df.pct_volta.map(percentual),
            },
        )

    ver_dados(todas, {"qtd_trechos": inteiro, "percentual": percentual,
                      "qtd_volta": inteiro, "qtd_sem_volta": inteiro,
                      "pct_volta": percentual})
