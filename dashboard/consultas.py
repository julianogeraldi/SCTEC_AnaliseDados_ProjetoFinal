"""
consultas.py
------------
Conexão com o PostgreSQL e execução de consultas, com cache do Streamlit
(o banco é consultado uma vez a cada 10 minutos, não a cada clique).
"""

import sys
from pathlib import Path

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL

# config.py fica na raiz do projeto (pasta acima de dashboard/)
RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.append(str(RAIZ))

from config import POSTGRES_CONFIG  # noqa: E402  (credenciais vêm do .env)


@st.cache_resource
def obter_engine():
    """Cria a engine SQLAlchemy uma única vez por sessão do servidor."""
    return create_engine(URL.create(
        "postgresql+psycopg2",
        username=POSTGRES_CONFIG["user"],
        password=POSTGRES_CONFIG["password"],
        host=POSTGRES_CONFIG["host"],
        port=POSTGRES_CONFIG["port"],
        database=POSTGRES_CONFIG["dbname"],
    ))


@st.cache_data(ttl=600, show_spinner="Consultando o banco...")
def consultar(sql_consulta):
    """Executa um SELECT e devolve um DataFrame (DECIMAL vira float)."""
    with obter_engine().connect() as conexao:
        return pd.read_sql(text(sql_consulta), conexao, coerce_float=True)
