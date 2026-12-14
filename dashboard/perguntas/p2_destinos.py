"""Pergunta 2 - Os 3 destinos com maior custo médio por viagem."""

import streamlit as st

from consultas import consultar
from estilo import (grafico_barras, inteiro, moeda, moeda_curta, numero_br,
                    ver_dados)

TITULO = "2. Os 3 destinos com maior custo médio por viagem"
ANCORA = "p2"

MINIMO_PADRAO = 30

# Camada Gold: gold_custo_destino = silver_trecho JOIN silver_viagem, por cidade de destino.
# Destino = cidade de destino dos trechos, sem a volta para a cidade de origem;
# cada viagem conta uma vez em cada cidade visitada.
SQL_DESTINOS = """
SELECT destino_cidade || ' / ' || COALESCE(destino_uf, 'Exterior') AS destino,
       qtd_viagens,
       custo_medio_viagem,
       duracao_media_dias,
       custo_total
  FROM gold_custo_destino
"""

SQL_MEDIA_GERAL = """
SELECT AVG(valor_total)  AS custo_medio,
       AVG(duracao_dias) AS duracao_media
  FROM silver_viagem
"""


def renderizar():
    todos = consultar(SQL_DESTINOS)
    geral = consultar(SQL_MEDIA_GERAL).iloc[0]

    minimo = st.slider(
        "Mínimo de viagens para a cidade entrar no ranking",
        min_value=1, max_value=200, value=MINIMO_PADRAO, step=1,
        help="Evita que uma única viagem muito cara defina o ranking. "
             f"O padrão ({MINIMO_PADRAO}) é o usado na análise do notebook.",
    )
    df = (todos[todos.qtd_viagens >= minimo]
          .sort_values("custo_medio_viagem", ascending=False)
          .head(10)
          .reset_index(drop=True))
    if df.empty:
        st.warning("Nenhuma cidade tem essa quantidade de viagens.")
        return

    top3 = df.head(3)
    vezes = top3.custo_medio_viagem.min() / geral.custo_medio

    col_resposta, col_grafico = st.columns([1, 2.3], gap="large")
    with col_resposta:
        st.metric("1º lugar", top3.iloc[0].destino,
                  f"{moeda(top3.iloc[0].custo_medio_viagem)} por viagem",
                  delta_color="off")
        st.markdown("\n".join(
            f"{i}. **{r.destino}**: {moeda_curta(r.custo_medio_viagem)} por viagem "
            f"({inteiro(r.qtd_viagens)} viagens)"
            for i, r in enumerate(top3.itertuples(), start=1)
        ))
        # a conclusão sobre a duração só aparece se os dados a sustentarem
        permanencia_longa = top3.duracao_media_dias.min() >= 5 * geral.duracao_media
        conclusao = (": o custo vem da permanência longa, não da passagem."
                     if permanencia_longa else ".")
        st.info(
            f"Nesses destinos a viagem dura em média de "
            f"{numero_br(top3.duracao_media_dias.min(), 0)} a "
            f"{numero_br(top3.duracao_media_dias.max(), 0)} dias, contra "
            f"{numero_br(geral.duracao_media, 1)} dias na média geral. "
            f"O custo médio é pelo menos {int(vezes)} vezes o da viagem típica "
            f"({moeda(geral.custo_medio)}){conclusao}"
        )
        st.caption(f"Cidades com {inteiro(minimo)} viagens ou mais. Uma viagem com várias "
                   "cidades de destino conta em cada uma delas.")

    with col_grafico:
        grafico_barras(
            df,
            rotulo="destino",
            valor="custo_medio_viagem",
            formatar=moeda_curta,
            titulo=f"Custo médio por viagem nos 10 destinos mais caros (mín. {inteiro(minimo)} viagens)",
            eixo_x="Custo médio por viagem (R$)",
            eixo_y="Cidade de destino / UF",
            destaques=3,
            legenda=("3 maiores custos médios", "4º ao 10º"),
            detalhes={
                "Viagens": df.qtd_viagens.map(inteiro),
                "Duração média": df.duracao_media_dias.map(lambda v: f"{numero_br(v, 1)} dias"),
                "Custo total": df.custo_total.map(moeda_curta),
            },
        )

    ver_dados(df, {"qtd_viagens": inteiro, "custo_medio_viagem": moeda,
                   "duracao_media_dias": lambda v: numero_br(v, 1), "custo_total": moeda})
