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
etapa "3/7 Verificando o ambiente virtual e as dependências"

# 3a) venv: reaproveita se existir e funcionar; senão (inexistente, incompleto,
#     ou criado no Windows, com Scripts/ em vez de bin/) cria de novo
if [[ -x "$PY" ]] && "$PY" -m pip --version >/dev/null 2>&1; then
    echo "ambiente virtual encontrado em ${VENV}/"
else
    if [[ -e "$VENV" ]]; then
        echo "ambiente virtual em ${VENV}/ inválido ou incompleto; recriando..."
        rm -rf "$VENV"
    else
        echo "ambiente virtual não encontrado; criando em ${VENV}/ ..."
    fi
    if ! python3 -m venv "$VENV"; then
        rm -rf "$VENV"   # não deixa um venv pela metade para a próxima execução
        erro "não foi possível criar o venv (Debian/Ubuntu: sudo apt install python3-venv)."
    fi
    "$PY" -m pip install --quiet --upgrade pip
    echo "ambiente virtual criado."
fi

# 3b) pacotes: confere cada linha "pacote==versão" do requirements.txt e só
#     chama o pip se algum estiver faltando ou com versão diferente
sed -i 's/\r$//' requirements.txt   # remove CRLF, se houver
faltando=$("$PY" - <<'PY'
import re
from importlib.metadata import version, PackageNotFoundError

for linha in open("requirements.txt", encoding="utf-8"):
    linha = linha.split("#", 1)[0].strip()
    if not linha:
        continue
    m = re.match(r"^([A-Za-z0-9_.\-]+)\s*(?:==\s*([^\s;]+))?", linha)
    if not m:
        continue
    nome, esperada = m.groups()
    try:
        instalada = version(nome)
    except PackageNotFoundError:
        print(f"{nome} (não instalado)")
        continue
    if esperada and instalada != esperada:
        print(f"{nome} (instalado {instalada}, esperado {esperada})")
PY
)
if [[ -z "$faltando" ]]; then
    echo "todas as dependências do requirements.txt já estão instaladas."
else
    echo "pacotes a instalar/atualizar:"
    sed 's/^/  - /' <<< "$faltando"
    # sem --quiet: mostra o progresso (a instalação leva alguns minutos,
    # mais ainda se o projeto estiver em /mnt/c no WSL). --timeout/--retries
    # fazem a rede bloqueada virar erro em vez de ficar parado.
    "$PY" -m pip install --timeout 30 --retries 3 -r requirements.txt \
        || erro "falha ao instalar as dependências (verifique a conexão com a internet)."
    echo "dependências instaladas em ${VENV}/"
fi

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
