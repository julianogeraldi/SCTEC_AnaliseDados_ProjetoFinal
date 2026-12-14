# Viagens a Serviço do Governo Federal: pipeline de dados e análise

Pipeline de dados de ponta a ponta (ETL) sobre a base de **Viagens a Serviço** do
Portal da Transparência (janeiro a junho de 2025), seguindo a **Arquitetura Medallion**
(Raw → Silver → Gold) com **Python** e **PostgreSQL**, com um **dashboard** interativo
para as perguntas de negócio.

Projeto avaliativo do curso *Análise de Dados com Python [T7]*, Módulo 1 (SCTEC).

---

## O problema

O Portal da Transparência publica os dados de viagens a serviço em CSV, mas eles chegam
brutos: texto com vírgula decimal (`1272,97`), datas `DD/MM/AAAA`, encoding latin-1,
campos vazios e valores como "Sem informação" ou "Inválido". Nesse formato não dá para
somar, comparar nem cruzar as tabelas com segurança.

Este projeto transforma esses arquivos em informação confiável:

1. **Preserva o original** numa camada Raw, para auditoria e rastreabilidade;
2. **Limpa e tipa** os dados numa camada Silver, com chaves e constraints que garantem a
   integridade entre viagens, pagamentos, passagens e trechos;
3. **Responde perguntas de negócio** numa camada Gold, com métricas, gráficos e um dashboard.

---

## Arquitetura

```mermaid
flowchart LR
    DRIVE["Google Drive<br/>viagens_2025_6meses.zip"] -->|1_extrair.py<br/>download + extração| CSV["dados/<br/>4 CSVs (latin-1, ';')"]
    ZIP["base/<br/>cópia do zip em 7 partes"] -.->|se o download falhar| CSV
    CSV -->|1_extrair.py<br/>blocos de 50 mil linhas| RAW[("Raw<br/>raw_viagem<br/>raw_pagamento<br/>raw_passagem<br/>raw_trecho")]
    RAW -->|2_transformar.py<br/>texto → DECIMAL / DATE| SILVER[("Silver<br/>silver_viagem<br/>silver_pagamento<br/>silver_passagem<br/>silver_trecho")]
    SILVER -->|3_analise.ipynb<br/>JOIN + GROUP BY| GOLD[("Gold<br/>gold_* (tabelas)<br/>vw_gold_* (views)")]
    SILVER --> DASH["Dashboard<br/>Streamlit + Plotly"]
    GOLD --> DASH
    GOLD --> NB["Notebook<br/>tabelas + gráficos"]
```

| Camada | Tabelas | O que contém |
|---|---|---|
| **Raw** | `raw_viagem`, `raw_pagamento`, `raw_passagem`, `raw_trecho` | Cópia fiel dos CSVs: todas as colunas `VARCHAR`, sem constraints, com os formatos originais. |
| **Silver** | `silver_viagem`, `silver_pagamento`, `silver_passagem`, `silver_trecho` | Dados limpos e tipados (`DECIMAL`, `DATE`, `INT`), com PK, FK e constraints, mais as colunas calculadas `valor_total` e `duracao_dias`. |
| **Gold** | `gold_custo_orgao`, `gold_custo_destino`, `gold_orgao_pagador` (+ views `vw_gold_*`) | Agregações com JOIN + GROUP BY, criadas como **tabela** (fotografia, consulta rápida) e como **VIEW** (sempre atualizada). |

---

## Tecnologias

| Uso | Tecnologia |
|---|---|
| Linguagem | Python 3.12 |
| Banco de dados | PostgreSQL 16 |
| Acesso ao banco | psycopg2 (carga) e SQLAlchemy (análise) |
| Análise e gráficos | pandas, matplotlib, Jupyter |
| Dashboard | Streamlit e Plotly |
| Ambiente | Docker Compose (rodando no WSL 2) |

Técnicas aplicadas:

- **Arquitetura Medallion** (Raw, Silver, Gold);
- **Extração automatizada**: o zip é baixado do Google Drive em pedaços de 1 MB e validado antes de ser usado (se o link estiver errado, o Drive devolve HTML, e não um zip); se o download falhar, a Fase 1 usa a cópia guardada em `base/`;
- **Leitura em blocos** dos CSVs (50 mil linhas por vez) e inserção em lote com `execute_values`, para não estourar a memória com 1,9 milhão de linhas;
- **Idempotência**: `TRUNCATE` antes de cada carga (e `RESTART IDENTITY` na Silver), então reexecutar não duplica registros;
- **Resiliência**: cada carga roda numa transação dentro de `try/except`; se falhar, é feito rollback e a tabela volta ao estado anterior;
- **Modelagem relacional** com `PRIMARY KEY`, `FOREIGN KEY`, `NOT NULL`, `CHECK` e `UNIQUE` declarados no `CREATE TABLE`;
- **Credenciais fora do código**, no arquivo `.env` (ignorado pelo Git).

---

## Estrutura do repositório

```
├── 0_criar_banco.sql         # Fase 0: database + 8 tabelas (4 Raw + 4 Silver)
├── 1_extrair.py              # Fase 1: download do zip (Google Drive) + CSVs → camada Raw
├── 2_transformar.py          # Fase 2: Raw → Silver (tipagem, limpeza, colunas calculadas)
├── 3_analise.ipynb           # Fase 3: perguntas de negócio + camada Gold
├── main.py                   # executa as Fases 0, 1 e 2 em sequência
├── executar_docker.sh        # executa tudo com Docker Compose (pipeline + notebook + dashboard)
├── executar_local.sh         # executa tudo sem Docker (venv + PostgreSQL local)
├── config.py                 # parâmetros e leitura do .env
├── banco.py                  # conexão e funções utilitárias do PostgreSQL
├── dashboard/
│   ├── app.py                # página principal do dashboard
│   ├── consultas.py          # conexão e consultas (com cache)
│   ├── estilo.py             # formatação pt-BR e gráfico padrão
│   └── perguntas/            # um módulo por pergunta de negócio (p1 … p7)
├── base/                     # cópia do zip em 7 partes (usada se o download falhar)
├── docker-compose.yml        # serviços db (PostgreSQL), app (pipeline) e dashboard
├── Dockerfile
├── requirements.txt
├── .env.example              # modelo de credenciais
└── .gitignore
```

---

## Como executar

### Execução rápida (scripts)

Dois scripts shell executam o projeto inteiro (pipeline, notebook e dashboard) com um
comando:

```bash
git clone https://github.com/julianogeraldi/SCTEC_ProjetoFinal_AnaliseDados.git
cd SCTEC_ProjetoFinal_AnaliseDados

./executar_docker.sh     # com Docker (recomendado)
./executar_local.sh      # sem Docker: Python + PostgreSQL instalados na máquina
```

| | `executar_docker.sh` | `executar_local.sh` |
|---|---|---|
| Requisitos | Docker com Docker Compose | Python 3.10+ com `venv` e PostgreSQL rodando |
| `.env` | criado sozinho, com senha aleatória, se não existir | criado a partir do `.env.example`; o script para e pede a senha do seu PostgreSQL |
| Dependências | dentro da imagem Docker | instaladas num ambiente virtual `.venv/` |
| Dashboard | sobe em segundo plano (`docker compose stop` para parar) | roda no terminal (Ctrl+C para parar) |

Os dois terminam com o dashboard em **http://localhost:8501**. No Debian/Ubuntu, o que o
`executar_local.sh` precisa se instala com
`sudo apt install python3 python3-venv postgresql`.

### Passo a passo manual (Docker)

#### Pré-requisitos

- Docker com Docker Compose (testado no WSL 2 com Debian);
- Git.

#### 1. Clonar e configurar as credenciais

```bash
git clone https://github.com/julianogeraldi/SCTEC_ProjetoFinal_AnaliseDados.git
cd SCTEC_ProjetoFinal_AnaliseDados
cp .env.example .env
```

Edite o `.env` e defina uma senha em `POSTGRES_PASSWORD`. `POSTGRES_PORT` é a porta
em que o PostgreSQL fica acessível na sua máquina. Se a 5432 já estiver em uso, troque,
por exemplo, para `5433`.

#### 2. Subir o banco

```bash
docker compose up -d db
```

#### 3. Rodar o pipeline (extração + Fases 0, 1 e 2)

```bash
docker compose run --rm app
```

O `main.py` cria o database e as tabelas (`0_criar_banco.sql`), baixa o zip do Google Drive
(`DRIVE_FILE_ID` no `config.py`), extrai os CSVs para `dados/`, carrega a Raw e transforma
para a Silver. Leva cerca de 3 minutos e pode ser executado de novo sem duplicar dados.

Se o download falhar (sem internet ou link fora do ar), a Fase 1 avisa e usa a cópia do zip
guardada em `base/`. Em rede com proxy, defina `HTTPS_PROXY` no `.env`.

Também é possível rodar cada fase separadamente:

```bash
docker compose run --rm app python 1_extrair.py
docker compose run --rm app python 2_transformar.py
```

#### 4. Gerar a camada Gold e as análises (Fase 3)

```bash
docker compose run --rm app jupyter nbconvert --to notebook --execute --inplace 3_analise.ipynb
```

O notebook cria as tabelas `gold_*` e as views `vw_gold_*` e grava as tabelas e gráficos
no próprio arquivo, que pode ser lido direto no GitHub.

#### 5. Abrir o dashboard

```bash
docker compose up -d dashboard
```

Acesse **http://localhost:8501**. O dashboard lê as camadas Silver e Gold, por isso
depende dos passos 3 e 4.

> **Sem Docker:** o `executar_local.sh` faz o equivalente a esses passos com um PostgreSQL
> instalado na máquina: cria o `.venv`, instala o `requirements.txt` e roda `python main.py`,
> o notebook e `streamlit run dashboard/app.py`.

> **Builder do Docker:** se o `docker compose build` der *timeout* ao baixar a imagem do
> Python, use o builder padrão: `BUILDX_BUILDER=default docker compose build`.

---

## Modelagem da camada Silver

```mermaid
erDiagram
    silver_viagem ||--o{ silver_pagamento : "id_viagem"
    silver_viagem ||--o{ silver_passagem : "id_viagem"
    silver_viagem ||--o{ silver_trecho : "id_viagem"

    silver_viagem {
        VARCHAR id_viagem PK
        VARCHAR nome_orgao_superior "NOT NULL"
        DATE data_inicio
        DATE data_fim
        DECIMAL valor_diarias "CHECK >= 0"
        DECIMAL valor_total "calculado"
        INT duracao_dias "calculado"
    }
    silver_pagamento {
        INT id_pagamento PK
        VARCHAR id_viagem FK
        VARCHAR tipo_pagamento "NOT NULL"
        DECIMAL valor "CHECK >= 0"
    }
    silver_passagem {
        INT id_passagem PK
        VARCHAR id_viagem FK
        DECIMAL valor_passagem "CHECK >= 0"
        DECIMAL taxa_servico "CHECK >= 0"
        DATE data_emissao
    }
    silver_trecho {
        INT id_trecho PK
        VARCHAR id_viagem FK
        INT sequencia_trecho "UNIQUE com id_viagem"
        DECIMAL numero_diarias "CHECK >= 0"
    }
```

O diagrama mostra só as colunas com chaves e restrições. A definição completa está em
[`0_criar_banco.sql`](0_criar_banco.sql).

| Tabela | Constraint 1 | Constraint 2 |
|---|---|---|
| `silver_viagem` | `NOT NULL` em `nome_orgao_superior` | `CHECK (valor_diarias >= 0)` |
| `silver_pagamento` | `CHECK (valor >= 0)` | `NOT NULL` em `tipo_pagamento` |
| `silver_passagem` | `CHECK (valor_passagem >= 0)` | `CHECK (taxa_servico >= 0)` |
| `silver_trecho` | `CHECK (numero_diarias >= 0)` | `UNIQUE (id_viagem, sequencia_trecho)` |

O `AUTO_INCREMENT` do enunciado (sintaxe do MySQL) foi implementado com o equivalente do
PostgreSQL: `INT GENERATED BY DEFAULT AS IDENTITY`.

### Tratamento dos dados (Raw → Silver)

- **Conversões** com funções específicas em `2_transformar.py`:
  `texto_para_decimal` (`"1.272,97"` → `1272.97`), `texto_para_data`
  (`"25/01/2025"` → `2025-01-25`) e `texto_para_inteiro`. Texto vazio vira `NULL`.
- **Colunas calculadas:**
  - `valor_total = diárias + passagens + outros gastos − devolução` (custo líquido da viagem);
  - `duracao_dias = data_fim − data_inicio + 1` (conta o dia de ida e o de volta).
- **Integridade:** a `silver_viagem` é carregada primeiro, e pagamentos, passagens e trechos
  só entram se a viagem existir. Linhas que violariam PK, UNIQUE, NOT NULL ou CHECK são
  descartadas e contadas no resumo da execução, com o motivo.
- **Linhas repetidas em pagamentos foram mantidas.** 38.105 linhas de pagamento são
  idênticas a outra linha, mas o CSV não tem um id de pagamento, e a soma delas é o que bate
  com o `valor_diarias` das viagens (testado nas 5.998 viagens afetadas). São pagamentos
  legítimos de mesmo valor; removê-los subtrairia dinheiro de verdade.
- **Resultado:** as 1.879.385 linhas da Raw chegaram à Silver sem descarte, e as somas de
  valores da Raw e da Silver batem centavo a centavo.

---

## Dashboard

O dashboard responde as 7 perguntas de negócio numa única página:

- **Indicadores** no topo: viagens, custo total, total pago e trechos;
- **Uma seção por pergunta**, com a resposta em destaque, uma observação calculada a partir
  dos dados, um gráfico e a tabela com os dados ("Ver dados em tabela");
- **Gráficos de barras** com título, eixos nomeados e legenda. A resposta aparece em azul e
  o contexto em cinza (par de cores validado para daltonismo e contraste). Ao passar o mouse
  aparecem os detalhes de cada barra;
- **Filtro** de mínimo de viagens na pergunta dos destinos, para ver como o ranking muda;
- **Menu lateral** com atalhos para cada pergunta.

Os textos de resposta são gerados a partir das consultas, e não escritos à mão. Se os dados
forem recarregados, as conclusões acompanham.

---

## Conclusões e insights

Respostas obtidas com os dados de janeiro a junho de 2025 (341.860 viagens,
R$ 1,19 bilhão em custo).

| # | Pergunta | Resposta |
|---|---|---|
| 1 | Os 5 órgãos com maior custo total | Min. da Justiça e Segurança Pública (R$ 486,9 mi), Min. da Defesa (R$ 156,1 mi), Min. da Educação (R$ 111,3 mi), Min. do Meio Ambiente e Mudança do Clima (R$ 49,7 mi) e Min. da Previdência Social (R$ 40,4 mi) |
| 2 | Os 3 destinos com maior custo médio por viagem | Monte Negro/RO (R$ 85,7 mil), Sananduva/RS (R$ 79,6 mil) e Nonoai/RS (R$ 78,6 mil), entre cidades com ao menos 30 viagens |
| 3 | A viagem de maior duração e seu custo total | Viagem 0000000000020699856 (Min. da Previdência Social): 384 dias, custo total R$ 0,00 |
| 4 | Tipo de pagamento com maior valor médio | Diárias: R$ 2.078,28 por pagamento |
| 5 | Meio de transporte mais usado nos trechos | Veículo Oficial: 386.424 trechos (50,6%) |
| 6 | UF de destino que aparece em mais trechos | São Paulo: 82.722 trechos |
| 7 | Órgão que pagou mais no total | Fundo Nacional de Segurança Pública: R$ 278,5 mi (23,3% do total pago) |

**O que os dados mostram:**

- **O gasto é muito concentrado.** O Ministério da Justiça e Segurança Pública responde por
  41% do custo de viagens do semestre, mais que o 2º, 3º e 4º colocados juntos. Seu custo
  médio por viagem (R$ 6.428,84) é quase quatro vezes o do Ministério da Educação
  (R$ 1.704,44), que fez um número parecido de viagens.
- **O pagador confirma o mesmo órgão.** O Fundo Nacional de Segurança Pública, que mais pagou,
  destinou 100% dos pagamentos a viagens do Ministério da Justiça, e 95% desse valor foi em
  diárias.
- **Os destinos mais caros são missões longas, não viagens caras.** Monte Negro, Sananduva e
  Nonoai são municípios pequenos do interior; as viagens para lá duram em média de 234 a 260
  dias, contra 8,1 dias na média geral, e custam mais de 20 vezes a viagem típica (R$ 3.475,53).
  O custo vem das diárias acumuladas, não da passagem.
- **Custo zero não é erro.** A viagem mais longa (384 dias) e 18.553 viagens (5,4%) não têm
  diárias, passagens nem outros gastos registrados. Entre as 10 mais longas, três são de
  professores com destino no exterior, um perfil de afastamento para estudo sem diárias pagas.
- **Diárias e passagens são quase tudo.** Os dois tipos somam 99,6% do valor pago; a média das
  diárias é 10,6% maior que a das passagens.
- **Metade dos deslocamentos usa a frota oficial.** Veículo Oficial responde por 50,6% dos
  trechos, à frente do avião (30,5%).
- **São Paulo lidera de fato; o Distrito Federal é inflado pela volta para casa.** 53,5% dos
  trechos com destino ao DF são o servidor voltando para a cidade de origem; em SP são só
  26,9%. Sem esses trechos, SP continua em 1º com folga (60.472 trechos).
- **Há lacunas de transparência.** R$ 200,5 mi (16,8% do total pago) aparecem com órgão
  pagador "Sigiloso", 51.601 viagens têm destino "protegido por sigilo" e 26.659 trechos
  (3,5%) estão com meio de transporte "Inválido" na origem.

---

## Melhorias possíveis

- **Baixar direto do Portal da Transparência:** hoje o zip vem do Google Drive do curso, já
  recortado para jan-jun/2025. Baixar os arquivos mensais do portal tornaria o pipeline
  independente dessa cópia.
- **Carga mais rápida:** usar `COPY` do PostgreSQL em vez de `INSERT` em lote na Raw.
- **Carga incremental:** processar só os meses novos, em vez de recarregar tudo.
- **Testes automatizados** para as funções de conversão e para as regras da Silver, rodando
  em CI (GitHub Actions).
- **Orquestração** do pipeline (Airflow ou Prefect), com agendamento e alertas de falha.
- **Índices** nas colunas mais usadas pela Gold (`id_viagem`, `destino_uf`, `nome_orgao_pagador`).
- **Padronizar "Sem informação" e "Inválido"** para `NULL` na Silver, com uma coluna que
  indique a origem do valor ausente.
- **Publicar o dashboard** (Streamlit Community Cloud ou um servidor) e adicionar filtros por
  órgão e por mês.
