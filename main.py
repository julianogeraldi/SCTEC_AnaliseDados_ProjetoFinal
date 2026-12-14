import importlib
from pathlib import Path

import psycopg2
from psycopg2 import sql

from banco import conectar, executar
from config import POSTGRES_CONFIG

# Módulos com nome iniciado por número não aceitam "import" direto.
fase1 = importlib.import_module("1_extrair")
fase2 = importlib.import_module("2_transformar")

BASE_DIR = Path(__file__).resolve().parent
SCRIPT_FASE_0 = BASE_DIR / "0_criar_banco.sql"


def criar_database() -> None:
    """Cria o database configurado no .env, caso ainda não exista.
    CREATE DATABASE não roda dentro de transação, por isso usa autocommit
    e uma conexão ao database de manutenção 'postgres'."""
    nome = POSTGRES_CONFIG["dbname"]
    conexao = psycopg2.connect(**{**POSTGRES_CONFIG, "dbname": "postgres"})
    conexao.autocommit = True
    try:
        with conexao.cursor() as cursor:
            cursor.execute("SELECT 1 FROM pg_database WHERE datname = %s", (nome,))
            if cursor.fetchone():
                print(f"Database '{nome}' já existe.")
                return
            cursor.execute(
                sql.SQL("CREATE DATABASE {} ENCODING 'UTF8'").format(sql.Identifier(nome))
            )
            print(f"Database '{nome}' criado.")
    finally:
        conexao.close()


def ler_ddl_tabelas(caminho: Path) -> str:
    """Retorna a parte do 0_criar_banco.sql que fica após o '\\connect',
    ou seja, os DROP/CREATE TABLE. A parte anterior usa comandos do psql
    (\\gexec, \\connect), que o psycopg2 não entende; a criação do database
    é feita por criar_database()."""
    linhas = caminho.read_text(encoding="utf-8").splitlines()
    for i, linha in enumerate(linhas):
        if linha.strip().startswith("\\connect"):
            return "\n".join(linhas[i + 1:])
    raise ValueError(f"Linha '\\connect' não encontrada em {caminho.name}")


def atualizar_tabelas() -> None:
    """Fase 0: cria o database (se preciso) e recria as 8 tabelas
    (4 Raw + 4 Silver) executando o script 0_criar_banco.sql."""
    try:
        criar_database()
        ddl = ler_ddl_tabelas(SCRIPT_FASE_0)
        conexao = conectar()
        try:
            executar(conexao, ddl)
        finally:
            conexao.close()
        print(f"Tabelas atualizadas a partir de {SCRIPT_FASE_0.name}.")
    except (psycopg2.Error, RuntimeError, OSError, ValueError) as erro:
        print(f"Erro ao atualizar as tabelas: {erro}")
        raise


if __name__ == "__main__":
    atualizar_tabelas()                 # Fase 0
    fase1.executar_fase1()              # Fase 1 (download do Drive + Raw)
    fase2.carregar_camada_silver()      # Fase 2
