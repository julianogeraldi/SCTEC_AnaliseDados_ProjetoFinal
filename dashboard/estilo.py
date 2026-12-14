"""
estilo.py
---------
Formatação no padrão brasileiro e o gráfico de barras usado em todas as
perguntas.

Regras de dataviz aplicadas:
- Uma cor só para a resposta (azul) e um cinza neutro para o contexto.
  Par validado: separação para daltonismo ΔE 14,5 (mín. 8), visão normal
  ΔE 16,8 (mín. 15) e contraste >= 3:1 com o fundo branco.
- Barras finas com ponta arredondada, valor escrito na ponta, grade discreta.
- Texto sempre em tons de texto (nunca na cor da barra).
- Tooltip ao passar o mouse e tabela com os dados (ver_dados) em toda pergunta.
"""

import math

import plotly.graph_objects as go
import streamlit as st

COR_RESPOSTA = "#257de0"
COR_CONTEXTO = "#8b929c"
COR_TEXTO = "#191919"
COR_TEXTO_2 = "#666666"
COR_GRADE = "#ececec"


# ---------------------------------------------------------------------------
# Formatação (padrão brasileiro)
# ---------------------------------------------------------------------------
def numero_br(valor, casas=0):
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def moeda(valor):
    return f"R$ {numero_br(valor, 2)}"


def moeda_curta(valor):
    if abs(valor) >= 1e9:
        return f"R$ {numero_br(valor / 1e9, 2)} bi"
    if abs(valor) >= 1e6:
        return f"R$ {numero_br(valor / 1e6, 1)} mi"
    if abs(valor) >= 1e3:
        return f"R$ {numero_br(valor / 1e3, 1)} mil"
    return f"R$ {numero_br(valor, 0)}"


def inteiro(valor):
    return numero_br(valor, 0)


def percentual(valor):
    return f"{numero_br(valor, 1)}%"


def abreviar(nome, limite=48):
    nome = nome.replace("Ministério", "Min.")
    return nome if len(nome) <= limite else nome[: limite - 1] + "…"


# ---------------------------------------------------------------------------
# Gráfico
# ---------------------------------------------------------------------------
def marcas_do_eixo(maximo, quantidade=5):
    """Valores 'redondos' para o eixo (passo 1, 2, 2,5 ou 5 x 10^n)."""
    if maximo <= 0:
        return [0]
    bruto = maximo / quantidade
    magnitude = 10 ** math.floor(math.log10(bruto))
    passo = next(m * magnitude for m in (1, 2, 2.5, 5, 10) if m * magnitude >= bruto)
    return [i * passo for i in range(int(maximo // passo) + 1)]


def grafico_barras(df, rotulo, valor, formatar, titulo, eixo_x, eixo_y,
                   destaques=1, legenda=("Resposta", "Demais"), detalhes=None):
    """Barras horizontais, na ordem do DataFrame (a 1ª linha fica em cima).

    df          : dados já ordenados
    rotulo      : coluna com o nome de cada barra
    valor       : coluna com o tamanho da barra
    formatar    : função que formata o valor (texto da ponta e tooltip)
    destaques   : quantas barras do topo são a resposta (em azul)
    detalhes    : {"Rótulo no tooltip": série já formatada} com linhas extras
    """
    df = df.reset_index(drop=True)
    detalhes = detalhes or {}
    textos = df[valor].map(formatar)

    # tooltip: nome em negrito, valor e linhas extras
    linhas = [f"{eixo_x}: %{{customdata[0]}}"]
    colunas_extra = [textos]
    for i, (rotulo_extra, serie) in enumerate(detalhes.items(), start=1):
        linhas.append(f"{rotulo_extra}: %{{customdata[{i}]}}")
        colunas_extra.append(serie.reset_index(drop=True))
    modelo_tooltip = "<b>%{y}</b><br>" + "<br>".join(linhas) + "<extra></extra>"

    fig = go.Figure()
    grupos = ((df.index < destaques, COR_RESPOSTA, legenda[0]),
              (df.index >= destaques, COR_CONTEXTO, legenda[1]))
    for filtro, cor, nome in grupos:
        if not filtro.any():
            continue
        fig.add_bar(
            y=df.loc[filtro, rotulo],
            x=df.loc[filtro, valor],
            orientation="h",
            name=nome,
            marker=dict(color=cor, cornerradius=4),
            text=textos[filtro],
            textposition="outside",
            textfont=dict(color=COR_TEXTO, size=12),
            cliponaxis=False,
            customdata=list(zip(*(c[filtro] for c in colunas_extra))),
            hovertemplate=modelo_tooltip,
        )

    maior = float(df[valor].max())
    fig.update_layout(
        title=dict(text=f"<b>{titulo}</b>", x=0.01, xanchor="left", yref="container",
                   y=1, yanchor="top", pad=dict(t=8), font=dict(size=16, color=COR_TEXTO)),
        barmode="overlay",
        bargap=0.45,
        height=48 * len(df) + 170,
        # margem mínima à esquerda do tamanho do nome do eixo Y (que fica acima dos
        # rótulos); se os rótulos forem maiores, a margem automática cresce
        margin=dict(l=int(len(eixo_y) * 7.5) + 10, r=30, t=80, b=100),
        plot_bgcolor="white",
        paper_bgcolor="white",
        separators=",.",
        font=dict(color=COR_TEXTO_2, size=12),
        legend=dict(orientation="h", xref="container", x=0.5, xanchor="center",
                    yref="container", y=0, yanchor="bottom", font=dict(color=COR_TEXTO)),
        hoverlabel=dict(bgcolor="white", font=dict(color=COR_TEXTO)),
    )
    marcas = marcas_do_eixo(maior)
    fig.update_xaxes(title=eixo_x, range=[0, maior * 1.2], showgrid=True,
                     gridcolor=COR_GRADE, zeroline=False, showline=False,
                     tickvals=marcas, ticktext=[formatar(v) for v in marcas],
                     automargin=True)
    fig.update_yaxes(categoryorder="array", categoryarray=list(df[rotulo])[::-1],
                     tickfont=dict(color=COR_TEXTO), showgrid=False,
                     automargin=True, ticks="outside", ticklen=6, tickcolor="white")
    # nome do eixo Y acima da coluna de rótulos (padrão em barras horizontais)
    fig.add_annotation(text=eixo_y, xref="paper", x=0, xanchor="right",
                       yref="paper", y=1, yanchor="bottom", showarrow=False,
                       font=dict(color=COR_TEXTO_2, size=12))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})


def ver_dados(df, formatos):
    """Tabela com os dados do gráfico (acessibilidade e conferência)."""
    with st.expander("Ver dados em tabela"):
        st.dataframe(df.style.format(formatos), hide_index=True, use_container_width=True)
