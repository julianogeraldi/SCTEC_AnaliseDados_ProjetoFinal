"""Pergunta 7 - Qual órgão pagou mais no total?"""

import streamlit as st

from consultas import consultar
from estilo import (abreviar, grafico_barras, inteiro, moeda, moeda_curta,
                    percentual, ver_dados)

TITULO = "7. Qual órgão pagou mais no total?"
ANCORA = "p7"

# Valor que o portal usa quando o órgão pagador não é divulgado
VALOR_SIGILOSO = "Sigiloso"

# Camada Gold: gold_orgao_pagador = silver_pagamento JOIN silver_viagem, por órgão pagador.
# Para cada um dos 10 maiores, busca o órgão superior das viagens que ele mais pagou
# (outro JOIN pagamento x viagem), para mostrar a quem o pagador está ligado.
SQL = """
WITH ranking AS (
    SELECT nome_orgao_pagador,
           qtd_pagamentos,
           qtd_viagens,
           total_pago,
           total_diarias,
           total_passagens,
           100.0 * total_pago / SUM(total_pago) OVER () AS percentual
      FROM gold_orgao_pagador
     ORDER BY total_pago DESC
     LIMIT 10
), superior AS (
    SELECT p.nome_orgao_pagador,
           v.nome_orgao_superior,
           SUM(p.valor) AS valor,
           ROW_NUMBER() OVER (PARTITION BY p.nome_orgao_pagador
                              ORDER BY SUM(p.valor) DESC) AS posicao
      FROM silver_pagamento p
      JOIN silver_viagem v ON v.id_viagem = p.id_viagem
     WHERE p.nome_orgao_pagador IN (SELECT nome_orgao_pagador FROM ranking)
     GROUP BY p.nome_orgao_pagador, v.nome_orgao_superior
)
SELECT r.*,
       s.nome_orgao_superior                AS principal_orgao_superior,
       100.0 * s.valor / r.total_pago       AS pct_principal_orgao_superior
  FROM ranking r
  LEFT JOIN superior s
         ON s.nome_orgao_pagador = r.nome_orgao_pagador AND s.posicao = 1
 ORDER BY r.total_pago DESC
"""

SQL_TOTAL = "SELECT SUM(total_pago) AS total FROM gold_orgao_pagador"


def renderizar():
    df = consultar(SQL)
    total = consultar(SQL_TOTAL).iloc[0].total
    lider = df.iloc[0]

    col_resposta, col_grafico = st.columns([1, 2.3], gap="large")
    with col_resposta:
        st.metric("Órgão que mais pagou", abreviar(lider.nome_orgao_pagador, 40),
                  f"{moeda_curta(lider.total_pago)} · {percentual(lider.percentual)} do total",
                  delta_color="off")
        st.markdown(
            f"**{lider.nome_orgao_pagador}**  \n"
            f"{inteiro(lider.qtd_pagamentos)} pagamentos em {inteiro(lider.qtd_viagens)} viagens, "
            f"de um total de {moeda_curta(total)} pagos no semestre."
        )

        frases = []
        if lider.principal_orgao_superior:
            frases.append(
                f"{percentual(lider.pct_principal_orgao_superior)} do que ele pagou foi para "
                f"viagens do {lider.principal_orgao_superior}."
            )
        if lider.total_pago > 0:
            frases.append(
                f"Diárias são {percentual(100 * lider.total_diarias / lider.total_pago)} "
                "desse valor."
            )
        sigiloso = df[df.nome_orgao_pagador == VALOR_SIGILOSO]
        if not sigiloso.empty:
            linha = sigiloso.iloc[0]
            posicao = int(sigiloso.index[0]) + 1
            frases.append(
                f"O {posicao}º lugar, com {moeda_curta(linha.total_pago)} "
                f"({percentual(linha.percentual)}), aparece como \"{VALOR_SIGILOSO}\": são "
                "pagamentos cujo órgão pagador não é divulgado."
            )
        st.info(" ".join(frases))
        st.caption("Órgão pagador = quem efetivamente fez o pagamento, que pode ser diferente "
                   "do órgão superior que solicitou a viagem (Pergunta 1).")

    with col_grafico:
        grafico_barras(
            df.assign(pagador=df.nome_orgao_pagador.map(abreviar)),
            rotulo="pagador",
            valor="total_pago",
            formatar=moeda_curta,
            titulo="Total pago por órgão pagador (10 maiores)",
            eixo_x="Total pago (R$)",
            eixo_y="Órgão pagador",
            destaques=1,
            legenda=("Órgão que mais pagou", "Demais órgãos"),
            detalhes={
                "Participação no total": df.percentual.map(percentual),
                "Pagamentos": df.qtd_pagamentos.map(inteiro),
                "Viagens": df.qtd_viagens.map(inteiro),
                "Principal órgão superior": df.principal_orgao_superior.fillna("-").map(
                    lambda v: abreviar(v, 45)),
            },
        )

    ver_dados(df, {"qtd_pagamentos": inteiro, "qtd_viagens": inteiro, "total_pago": moeda,
                   "total_diarias": moeda, "total_passagens": moeda,
                   "percentual": percentual, "pct_principal_orgao_superior": percentual})
