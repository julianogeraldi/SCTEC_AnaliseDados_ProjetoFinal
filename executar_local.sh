#!/usr/bin/env bash
# =============================================================================
# executar_local.sh
# Executa o projeto inteiro SEM Docker:
#   ambiente virtual Python -> pipeline (Fases 0, 1 e 2)
#   -> notebook (Fase 3 / Gold) -> dashboard em http://localhost:8501
#
# Uso:  ./executar_local.sh
# Requisitos:
#   - Python 3.10 ou mais novo, com o módulo venv
#     (Debian/Ubuntu: sudo apt install python3 python3-venv)
#   - PostgreSQL instalado e rodando
#     (Debian/Ubuntu: sudo apt install postgresql && sudo service postgresql start)
#   - .env com host, porta, usuário e senha desse PostgreSQL
#     (o usuário precisa poder criar databases; o "postgres" pode)
# =============================================================================
set -euo pipefail

# roda sempre a partir da pasta do projeto (onde está este script)
cd "$(dirname "$(readlink -f "$0")")"

etapa() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
erro()  { printf '\033[1;31mERRO:\033[0m %s\n' "$*" >&2; exit 1; }

VENV=".venv"
PY="${VENV}/bin/python"

# -----------------------------------------------------------------------------
etapa "1/7 Verificando o Python"
command -v python3 >/dev/null 2>&1 \
    || erro "python3 não encontrado (Debian/Ubuntu: sudo apt install python3 python3-venv)."
python3 - <<'PY' || erro "é preciso Python 3.10 ou mais novo."
import sys
sys.exit(0 if sys.version_info >= (3, 10) else 1)
PY
python3 --version

# -----------------------------------------------------------------------------
etapa "2/7 Conferindo o arquivo .env"
if [[ ! -f .env ]]; then
    [[ -f .env.example ]] || erro ".env.example não encontrado."
    cp .env.example .env
    erro ".env criado a partir do .env.example. Preencha POSTGRES_PASSWORD (e a porta,
       se o seu PostgreSQL não usar a 5432) e rode o script de novo."
fi
sed -i 's/\r$//' .env   # remove quebras de linha do Windows (CRLF), se houver
grep -qE '^POSTGRES_PASSWORD=$' .env \
    && erro "defina POSTGRES_PASSWORD no .env com a senha do seu PostgreSQL."
if grep -q '^POSTGRES_PASSWORD=sua_senha_aqui$' .env; then
    echo "AVISO: POSTGRES_PASSWORD ainda é o valor de exemplo (sua_senha_aqui);"
    echo "       se a conexão falhar no passo 4, coloque no .env a senha do seu PostgreSQL."
fi
echo ".env encontrado."

# -----------------------------------------------------------------------------
etapa "3/7 Criando o ambiente virtual e instalando as dependências"
if [[ ! -x "$PY" ]]; then
    python3 -m venv "$VENV" \
        || erro "não foi possível criar o venv (Debian/Ubuntu: sudo apt install python3-venv)."
fi
"$PY" -m pip install --quiet --upgrade pip
"$PY" -m pip install --quiet -r requirements.txt
echo "dependências instaladas em ${VENV}/"

# -----------------------------------------------------------------------------
etapa "4/7 Testando a conexão com o PostgreSQL"
"$PY" - <<'PY' || erro "sem conexão com o PostgreSQL. Ele está rodando? O .env está certo?"
import psycopg2
from config import POSTGRES_CONFIG

# conecta no database de manutenção: o do projeto ainda pode não existir
cfg = {**POSTGRES_CONFIG, "dbname": "postgres"}
with psycopg2.connect(**cfg, connect_timeout=5) as conexao:
    versao = conexao.server_version
print(f"conectado em {cfg['host']}:{cfg['port']} (PostgreSQL {versao // 10000})")
PY

# -----------------------------------------------------------------------------
etapa "5/7 Pipeline: Fase 0 (tabelas), Fase 1 (download + Raw) e Fase 2 (Silver)"
"$PY" main.py

# -----------------------------------------------------------------------------
etapa "6/7 Fase 3: camada Gold e análises (3_analise.ipynb)"
"$PY" -m jupyter nbconvert --to notebook --execute --inplace 3_analise.ipynb

# -----------------------------------------------------------------------------
etapa "7/7 Iniciando o dashboard (Ctrl+C para encerrar)"
echo "Dashboard: http://localhost:8501"
exec "$PY" -m streamlit run dashboard/app.py \
    --server.address 0.0.0.0 --server.port 8501 --server.headless true
