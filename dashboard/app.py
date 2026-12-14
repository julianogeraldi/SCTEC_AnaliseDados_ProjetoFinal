"""
app.py
------
Dashboard das Viagens a Serviço (jan-jun/2025), lendo as camadas Silver e
Gold do PostgreSQL.

Executar (Docker, no WSL):  docker compose up -d dashboard
Abrir:                      http://localhost:8501

Cada pergunta de negócio é um módulo em dashboard/perguntas/.
"""

import sys
from pathlib import Path

import streamlit as st
from sqlalchemy.exc import SQLAlchemyError

# garante que os módulos de dashboard/ sejam encontrados em qualquer forma de execução
PASTA_DASHBOARD = str(Path(__file__).resolve().parent)
if PASTA_DASHBOARD not in sys.path:
    sys.path.insert(0, PASTA_DASHBOARD)

from consultas import consultar  # noqa: E402
from estilo import inteiro, moeda_curta  # noqa: E402
from perguntas import PERGUNTAS  # noqa: E402

st.set_page_config(page_title="Viagens a Serviço 2025", page_icon="✈️", layout="wide")


def cabecalho():
    st.title("Viagens a Serviço do Governo Federal")
    st.caption("Portal da Transparência · janeiro a junho de 2025 · "
               "pipeline Raw → Silver → Gold em PostgreSQL")

    kpis = consultar("""
        SELECT (SELECT COUNT(*)         FROM silver_viagem)    AS viagens,
               (SELECT SUM(valor_total) FROM silver_viagem)    AS custo_total,
               (SELECT SUM(valor)       FROM silver_pagamento) AS total_pago,
               (SELECT COUNT(*)         FROM silver_trecho)    AS trechos
    """).iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Viagens", inteiro(kpis.viagens))
    c2.metric("Custo total das viagens", moeda_curta(kpis.custo_total))
    c3.metric("Total pago", moeda_curta(kpis.total_pago))
    c4.metric("Trechos percorridos", inteiro(kpis.trechos))


def menu_lateral():
    st.sidebar.header("Perguntas de negócio")
    for modulo in PERGUNTAS:
        st.sidebar.markdown(f"[{modulo.TITULO}](#{modulo.ANCORA})")
    st.sidebar.divider()
    st.sidebar.caption("Em azul: a resposta da pergunta. Em cinza: o contexto. "
                       "Passe o mouse nas barras para ver os detalhes.")


try:
    cabecalho()
    menu_lateral()
    for modulo in PERGUNTAS:
        st.divider()
        st.header(modulo.TITULO, anchor=modulo.ANCORA)
        try:
            modulo.renderizar()
        except SQLAlchemyError as erro:
            st.error(f"Não foi possível carregar esta pergunta: {erro.__class__.__name__}. "
                     "Confira se as Fases 0-3 foram executadas (main.py e 3_analise.ipynb).")
except SQLAlchemyError as erro:
    st.error(f"Sem conexão com o banco ({erro.__class__.__name__}). "
             "Verifique o .env e se o container do PostgreSQL está rodando.")
