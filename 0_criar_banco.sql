-- =============================================================================
-- 0_criar_banco.sql
-- Fase 0 - Criacao do database e das 8 tabelas (4 Raw + 4 Silver) - PostgreSQL
--
-- Execucao:
--   * via Python: python main.py  (funcao atualizar_tabelas)
--   * via psql:   psql -U postgres -f 0_criar_banco.sql
--
-- O script e idempotente: pode ser executado varias vezes. As tabelas sao
-- removidas e recriadas a cada execucao.
-- =============================================================================


-- -----------------------------------------------------------------------------
-- 1) DATABASE
-- PostgreSQL nao tem "CREATE DATABASE IF NOT EXISTS"; o \gexec do psql so
-- executa o CREATE quando o database ainda nao existe.
-- -----------------------------------------------------------------------------
SELECT 'CREATE DATABASE transparencia ENCODING ''UTF8'''
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'transparencia')\gexec

\connect transparencia


-- -----------------------------------------------------------------------------
-- 2) LIMPEZA (ordem inversa das dependencias; CASCADE remove FKs e views)
-- -----------------------------------------------------------------------------
DROP TABLE IF EXISTS silver_trecho    CASCADE;
DROP TABLE IF EXISTS silver_passagem  CASCADE;
DROP TABLE IF EXISTS silver_pagamento CASCADE;
DROP TABLE IF EXISTS silver_viagem    CASCADE;

DROP TABLE IF EXISTS raw_trecho    CASCADE;
DROP TABLE IF EXISTS raw_passagem  CASCADE;
DROP TABLE IF EXISTS raw_pagamento CASCADE;
DROP TABLE IF EXISTS raw_viagem    CASCADE;


-- =============================================================================
-- 3) CAMADA RAW
-- Copia fiel dos CSVs: todas as colunas VARCHAR, sem nenhuma constraint.
-- Os valores ficam como no arquivo (virgula decimal, datas DD/MM/AAAA).
-- =============================================================================

-- 2025_Viagem.csv (22 colunas)
CREATE TABLE raw_viagem (
    id_viagem                VARCHAR,  -- Identificador do processo de viagem
    num_proposta             VARCHAR,  -- Numero da Proposta (PCDP)
    situacao                 VARCHAR,  -- Situacao
    viagem_urgente           VARCHAR,  -- Viagem Urgente
    justificativa_urgencia   VARCHAR,  -- Justificativa Urgencia Viagem
    cod_orgao_superior       VARCHAR,  -- Codigo do orgao superior
    nome_orgao_superior      VARCHAR,  -- Nome do orgao superior
    cod_orgao_solicitante    VARCHAR,  -- Codigo orgao solicitante
    nome_orgao_solicitante   VARCHAR,  -- Nome orgao solicitante
    cpf_viajante             VARCHAR,  -- CPF viajante
    nome_viajante            VARCHAR,  -- Nome
    cargo                    VARCHAR,  -- Cargo
    funcao                   VARCHAR,  -- Funcao
    descricao_funcao         VARCHAR,  -- Descricao Funcao
    data_inicio              VARCHAR,  -- Periodo - Data de inicio
    data_fim                 VARCHAR,  -- Periodo - Data de fim
    destinos                 VARCHAR,  -- Destinos
    motivo                   VARCHAR,  -- Motivo
    valor_diarias            VARCHAR,  -- Valor diarias
    valor_passagens          VARCHAR,  -- Valor passagens
    valor_devolucao          VARCHAR,  -- Valor devolucao
    valor_outros_gastos      VARCHAR   -- Valor outros gastos
);

-- 2025_Pagamento.csv (10 colunas)
CREATE TABLE raw_pagamento (
    id_viagem                VARCHAR,  -- Identificador do processo de viagem
    num_proposta             VARCHAR,  -- Numero da Proposta (PCDP)
    cod_orgao_superior       VARCHAR,  -- Codigo do orgao superior
    nome_orgao_superior      VARCHAR,  -- Nome do orgao superior
    cod_orgao_pagador        VARCHAR,  -- Codigo do orgao pagador
    nome_orgao_pagador       VARCHAR,  -- Nome do orgao pagador
    cod_ug_pagadora          VARCHAR,  -- Codigo da unidade gestora pagadora
    nome_ug_pagadora         VARCHAR,  -- Nome da unidade gestora pagadora
    tipo_pagamento           VARCHAR,  -- Tipo de pagamento
    valor                    VARCHAR   -- Valor
);

-- 2025_Passagem.csv (19 colunas)
CREATE TABLE raw_passagem (
    id_viagem                VARCHAR,  -- Identificador do processo de viagem
    num_proposta             VARCHAR,  -- Numero da Proposta (PCDP)
    meio_transporte          VARCHAR,  -- Meio de transporte
    pais_origem_ida          VARCHAR,  -- Pais - Origem ida
    uf_origem_ida            VARCHAR,  -- UF - Origem ida
    cidade_origem_ida        VARCHAR,  -- Cidade - Origem ida
    pais_destino_ida         VARCHAR,  -- Pais - Destino ida
    uf_destino_ida           VARCHAR,  -- UF - Destino ida
    cidade_destino_ida       VARCHAR,  -- Cidade - Destino ida
    pais_origem_volta        VARCHAR,  -- Pais - Origem volta
    uf_origem_volta          VARCHAR,  -- UF - Origem volta
    cidade_origem_volta      VARCHAR,  -- Cidade - Origem volta
    pais_destino_volta       VARCHAR,  -- Pais - Destino volta
    uf_destino_volta         VARCHAR,  -- UF - Destino volta
    cidade_destino_volta     VARCHAR,  -- Cidade - Destino volta
    valor_passagem           VARCHAR,  -- Valor da passagem
    taxa_servico             VARCHAR,  -- Taxa de servico
    data_emissao             VARCHAR,  -- Data da emissao/compra
    hora_emissao             VARCHAR   -- Hora da emissao/compra
);

-- 2025_Trecho.csv (14 colunas)
CREATE TABLE raw_trecho (
    id_viagem                VARCHAR,  -- Identificador do processo de viagem
    num_proposta             VARCHAR,  -- Numero da Proposta (PCDP)
    sequencia_trecho         VARCHAR,  -- Sequencia Trecho
    origem_data              VARCHAR,  -- Origem - Data
    origem_pais              VARCHAR,  -- Origem - Pais
    origem_uf                VARCHAR,  -- Origem - UF
    origem_cidade            VARCHAR,  -- Origem - Cidade
    destino_data             VARCHAR,  -- Destino - Data
    destino_pais             VARCHAR,  -- Destino - Pais
    destino_uf               VARCHAR,  -- Destino - UF
    destino_cidade           VARCHAR,  -- Destino - Cidade
    meio_transporte          VARCHAR,  -- Meio de transporte
    numero_diarias           VARCHAR,  -- Numero Diarias
    missao                   VARCHAR   -- Missao?
);


-- =============================================================================
-- 4) CAMADA SILVER
-- Dados tipados, com PRIMARY KEY, FOREIGN KEY e 2 constraints extras por
-- tabela (NOT NULL / CHECK / UNIQUE), todas declaradas no CREATE TABLE.
-- silver_viagem e criada primeiro porque as outras 3 apontam para ela.
-- =============================================================================

CREATE TABLE silver_viagem (
    id_viagem            VARCHAR(20)    NOT NULL,
    num_proposta         VARCHAR(20),
    situacao             VARCHAR(50),
    viagem_urgente       VARCHAR(5),
    cod_orgao_superior   VARCHAR(20),
    nome_orgao_superior  VARCHAR(255)   NOT NULL,      -- constraint extra 1
    nome_viajante        VARCHAR(255),
    cargo                VARCHAR(255),
    data_inicio          DATE,
    data_fim             DATE,
    destinos             VARCHAR(4000),
    motivo               VARCHAR(4000),
    valor_diarias        DECIMAL(10, 2),
    valor_passagens      DECIMAL(10, 2),
    valor_devolucao      DECIMAL(10, 2),
    valor_outros_gastos  DECIMAL(10, 2),
    valor_total          DECIMAL(12, 2),               -- calculado na Fase 2
    duracao_dias         INT,                          -- calculado na Fase 2

    CONSTRAINT pk_silver_viagem
        PRIMARY KEY (id_viagem),
    CONSTRAINT ck_silver_viagem_valor_diarias             -- constraint extra 2
        CHECK (valor_diarias >= 0)
);

CREATE TABLE silver_pagamento (
    id_pagamento         INT            GENERATED BY DEFAULT AS IDENTITY,
    id_viagem            VARCHAR(20)    NOT NULL,
    num_proposta         VARCHAR(20),
    nome_orgao_pagador   VARCHAR(255),
    nome_ug_pagadora     VARCHAR(255),
    tipo_pagamento       VARCHAR(50)    NOT NULL,      -- constraint extra 2
    valor                DECIMAL(10, 2),

    CONSTRAINT pk_silver_pagamento
        PRIMARY KEY (id_pagamento),
    CONSTRAINT fk_silver_pagamento_viagem
        FOREIGN KEY (id_viagem) REFERENCES silver_viagem (id_viagem),
    CONSTRAINT ck_silver_pagamento_valor                  -- constraint extra 1
        CHECK (valor >= 0)
);

CREATE TABLE silver_passagem (
    id_passagem          INT            GENERATED BY DEFAULT AS IDENTITY,
    id_viagem            VARCHAR(20)    NOT NULL,
    meio_transporte      VARCHAR(50),
    pais_origem_ida      VARCHAR(60),
    uf_origem_ida        VARCHAR(40),
    cidade_origem_ida    VARCHAR(80),
    pais_destino_ida     VARCHAR(60),
    uf_destino_ida       VARCHAR(40),
    cidade_destino_ida   VARCHAR(80),
    valor_passagem       DECIMAL(10, 2),
    taxa_servico         DECIMAL(10, 2),
    data_emissao         DATE,

    CONSTRAINT pk_silver_passagem
        PRIMARY KEY (id_passagem),
    CONSTRAINT fk_silver_passagem_viagem
        FOREIGN KEY (id_viagem) REFERENCES silver_viagem (id_viagem),
    CONSTRAINT ck_silver_passagem_valor_passagem          -- constraint extra 1
        CHECK (valor_passagem >= 0),
    CONSTRAINT ck_silver_passagem_taxa_servico            -- constraint extra 2
        CHECK (taxa_servico >= 0)
);

CREATE TABLE silver_trecho (
    id_trecho            INT            GENERATED BY DEFAULT AS IDENTITY,
    id_viagem            VARCHAR(20)    NOT NULL,
    sequencia_trecho     INT,
    origem_data          DATE,
    origem_uf            VARCHAR(40),
    origem_cidade        VARCHAR(80),
    destino_data         DATE,
    destino_uf           VARCHAR(40),
    destino_cidade       VARCHAR(80),
    meio_transporte      VARCHAR(50),
    numero_diarias       DECIMAL(10, 2),

    CONSTRAINT pk_silver_trecho
        PRIMARY KEY (id_trecho),
    CONSTRAINT fk_silver_trecho_viagem
        FOREIGN KEY (id_viagem) REFERENCES silver_viagem (id_viagem),
    CONSTRAINT ck_silver_trecho_numero_diarias            -- constraint extra 1
        CHECK (numero_diarias >= 0),
    CONSTRAINT uq_silver_trecho_viagem_sequencia          -- constraint extra 2
        UNIQUE (id_viagem, sequencia_trecho)
);
