#!/usr/bin/env bash
# =============================================================================
# executar_docker.sh
# Executa o projeto inteiro com Docker Compose:
#   banco (PostgreSQL) -> pipeline (Fases 0, 1 e 2) -> notebook (Fase 3 / Gold)
#   -> dashboard em http://localhost:8501
#
# Uso:  ./executar_docker.sh
# Requisitos: Docker com o plugin "docker compose" (Linux ou WSL 2).
# =============================================================================
set -euo pipefail

# roda sempre a partir da pasta do projeto (onde está este script)
cd "$(dirname "$(readlink -f "$0")")"

etapa() { printf '\n\033[1;34m==> %s\033[0m\n' "$*"; }
aviso() { printf '\033[1;33mAVISO:\033[0m %s\n' "$*"; }
erro()  { printf '\033[1;31mERRO:\033[0m %s\n' "$*" >&2; exit 1; }

# -----------------------------------------------------------------------------
etapa "1/7 Verificando o Docker"
command -v docker >/dev/null 2>&1 \
    || erro "Docker não encontrado. Instale o Docker ou use ./executar_local.sh"
docker compose version >/dev/null 2>&1 \
    || erro "plugin 'docker compose' não encontrado. Instale o Docker Compose v2."
docker info >/dev/null 2>&1 \
    || erro "o serviço do Docker não está rodando (tente: sudo service docker start)."
docker compose version

# -----------------------------------------------------------------------------
etapa "2/7 Conferindo o arquivo .env"
if [[ ! -f .env ]]; then
    [[ -f .env.example ]] || erro ".env.example não encontrado."
    # cria o .env a partir do modelo, com uma senha aleatória
    senha="$(tr -dc 'A-Za-z0-9' </dev/urandom | head -c 24 || true)"
    sed -e "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=${senha}/" .env.example > .env
    echo ".env criado a partir do .env.example, com uma senha aleatória."
else
    echo ".env encontrado."
fi
# o Docker Compose não aceita quebra de linha do Windows (CRLF) no .env
sed -i 's/\r$//' .env

porta="$(grep -E '^POSTGRES_PORT=' .env | cut -d= -f2 || true)"
porta="${porta:-5432}"
# porta ocupada por outro programa? (se for o nosso próprio banco, tudo bem)
# obs.: a saída vai para variáveis antes do grep -q, para não cair no SIGPIPE do pipefail
if command -v ss >/dev/null 2>&1; then
    portas_em_uso="$(ss -ltn 2>/dev/null || true)"
    banco_rodando="$(docker compose ps --status running --services 2>/dev/null || true)"
    if grep -q ":${porta} " <<<"$portas_em_uso" && ! grep -qx db <<<"$banco_rodando"; then
        aviso "a porta ${porta} já está em uso por outro programa."
        aviso "troque POSTGRES_PORT no .env (ex.: 5433) e rode o script de novo."
        exit 1
    fi
fi
echo "PostgreSQL ficará acessível em localhost:${porta}."

# -----------------------------------------------------------------------------
etapa "3/7 Construindo a imagem do Python (app e dashboard)"
if ! docker compose build app dashboard; then
    # em algumas instalações o builder padrão do buildx não acessa a internet
    aviso "build falhou; tentando de novo com o builder padrão do Docker."
    BUILDX_BUILDER=default docker compose build app dashboard
fi

# -----------------------------------------------------------------------------
etapa "4/7 Subindo o PostgreSQL"
docker compose up -d --wait db

# -----------------------------------------------------------------------------
etapa "5/7 Pipeline: Fase 0 (tabelas), Fase 1 (download + Raw) e Fase 2 (Silver)"
docker compose run --rm app python main.py

# -----------------------------------------------------------------------------
etapa "6/7 Fase 3: camada Gold e análises (3_analise.ipynb)"
docker compose run --rm app \
    jupyter nbconvert --to notebook --execute --inplace 3_analise.ipynb

# -----------------------------------------------------------------------------
etapa "7/7 Subindo o dashboard"
# --force-recreate: garante que o dashboard suba com o código atual
docker compose up -d --force-recreate dashboard

if command -v curl >/dev/null 2>&1; then
    for _ in $(seq 1 30); do
        if curl --noproxy '*' -fs http://127.0.0.1:8501/_stcore/health >/dev/null; then
            break
        fi
        sleep 1
    done
fi

cat <<'FIM'

Pronto!
  Dashboard:  http://localhost:8501
  Notebook:   3_analise.ipynb (já executado, com tabelas e gráficos)

Comandos úteis:
  docker compose logs -f dashboard   # acompanhar o dashboard
  docker compose stop                # parar banco e dashboard
  docker compose down                # remover os containers (os dados ficam no volume)
  docker compose down -v             # remover containers E o banco de dados
FIM
