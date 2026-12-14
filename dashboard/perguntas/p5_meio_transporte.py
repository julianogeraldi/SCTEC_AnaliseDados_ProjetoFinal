"""Pergunta 5 - Qual o meio de transporte mais usado nos trechos?"""

import streamlit as st

from consultas import consultar
from estilo import grafico_barras, inteiro, percentual, ver_dados

TITULO = "5. Qual o meio de transporte mais usado nos trechos?"
ANCORA = "p5"

# Valor que o Portal da Transparência usa quando o meio de transporte não é válido
VALOR_INVALIDO = "Inválido"

# Camada Silver: um registro por trecho percorrido.
SQL = """
SELECT COALESCE(meio_transporte, 'Não informado')        AS meio_transporte,
       COUNT(*)                                          AS qtd_trechos,
       100.0 * COUNT(*) / SUM(COUNT(*)) OVER ()          AS percentual
  FROM silver_trecho
 GROUP BY 1
 ORDER BY qtd_trechos DESC
"""


def renderizar():
    df = consultar(SQL)
    lider = df.iloc[0]
    total = df.qtd_trechos.sum()

    col_resposta, col_grafico = st.columns([1, 2.3], gap="large")
    with col_resposta:
        st.metric("Mais usado", lider.meio_transporte,
                  f"{inteiro(lider.qtd_trechos)} trechos · {percentual(lider.percentual)}",
                  delta_color="off")
        st.markdown(f"De **{inteiro(total)} trechos** percorridos no semestre.")

        frases = []
        if len(df) > 1:
            segundo = df.iloc[1]
            frases.append(
                f"{segundo.meio_transporte} vem em 2º, com {inteiro(segundo.qtd_trechos)} "
                f"trechos ({percentual(segundo.percentual)})."
            )
        invalido = df[df.meio_transporte == VALOR_INVALIDO]
        if not invalido.empty:
            linha = invalido.iloc[0]
            frases.append(
                f"{inteiro(linha.qtd_trechos)} trechos ({percentual(linha.percentual)}) vêm "
                f"marcados como \"{VALOR_INVALIDO}\" no portal: é um problema de qualidade do "
                "dado de origem, mantido na Silver para não esconder a informação."
            )
        if frases:
            st.info(" ".join(frases))

    with col_grafico:
        grafico_barras(
            df,
            rotulo="meio_transporte",
            valor="qtd_trechos",
            formatar=inteiro,
            titulo="Trechos por meio de transporte",
            eixo_x="Quantidade de trechos",
            eixo_y="Meio de transporte",
            destaques=1,
            legenda=("Mais usado", "Demais meios"),
            detalhes={"Participação": df.percentual.map(percentual)},
        )

    ver_dados(df, {"qtd_trechos": inteiro, "percentual": percentual})
