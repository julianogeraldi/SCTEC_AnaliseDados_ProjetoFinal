"""Pergunta 4 - Qual o tipo de pagamento com maior valor médio?"""

import streamlit as st

from consultas import consultar
from estilo import grafico_barras, inteiro, moeda, percentual, ver_dados

TITULO = "4. Qual o tipo de pagamento com maior valor médio?"
ANCORA = "p4"

# Camada Silver: valor já convertido de texto ("1272,97") para DECIMAL na Fase 2.
SQL = """
SELECT tipo_pagamento,
       COUNT(*)                                       AS qtd_pagamentos,
       AVG(valor)                                     AS valor_medio,
       SUM(valor)                                     AS valor_total,
       100.0 * SUM(valor) / SUM(SUM(valor)) OVER ()   AS percentual_do_total
  FROM silver_pagamento
 GROUP BY tipo_pagamento
 ORDER BY valor_medio DESC
"""


def renderizar():
    df = consultar(SQL)
    lider = df.iloc[0]
    segundo = df.iloc[1] if len(df) > 1 else None
    dois_maiores = df.nlargest(2, "valor_total")

    col_resposta, col_grafico = st.columns([1, 2.3], gap="large")
    with col_resposta:
        st.metric("Maior valor médio", lider.tipo_pagamento,
                  f"{moeda(lider.valor_medio)} por pagamento", delta_color="off")
        st.markdown(
            f"**{inteiro(lider.qtd_pagamentos)} pagamentos** de "
            f"{lider.tipo_pagamento.lower()}, somando {moeda(lider.valor_total)} "
            f"({percentual(lider.percentual_do_total)} de tudo o que foi pago)."
        )
        frases = []
        if segundo is not None:
            acima = 100 * (lider.valor_medio / segundo.valor_medio - 1)
            frases.append(
                f"{segundo.tipo_pagamento.capitalize()} vem em 2º, com média de "
                f"{moeda(segundo.valor_medio)}; a média de {lider.tipo_pagamento.lower()} "
                f"é {percentual(acima)} maior."
            )
        participacao_dois = dois_maiores.percentual_do_total.sum()
        frase = (f"{' e '.join(t.lower() for t in dois_maiores.tipo_pagamento).capitalize()} "
                 f"somam {percentual(participacao_dois)} do valor pago no semestre")
        if len(df) > 2 and participacao_dois >= 95:
            frase += "; os demais tipos são pagamentos pequenos e pouco frequentes"
        frases.append(frase + ".")
        st.info(" ".join(frases))

    with col_grafico:
        grafico_barras(
            df,
            rotulo="tipo_pagamento",
            valor="valor_medio",
            formatar=moeda,
            titulo="Valor médio por tipo de pagamento",
            eixo_x="Valor médio por pagamento (R$)",
            eixo_y="Tipo de pagamento",
            destaques=1,
            legenda=("Maior valor médio", "Demais tipos"),
            detalhes={
                "Pagamentos": df.qtd_pagamentos.map(inteiro),
                "Valor total": df.valor_total.map(moeda),
                "Participação no total pago": df.percentual_do_total.map(percentual),
            },
        )

    ver_dados(df, {"qtd_pagamentos": inteiro, "valor_medio": moeda,
                   "valor_total": moeda, "percentual_do_total": percentual})
