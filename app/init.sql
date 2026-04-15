-- init.sql
CREATE EXTENSION IF NOT EXISTS vector;

-- 1. Tabela de Dados Numéricos (Macroeconomia)
CREATE TABLE IF NOT EXISTS fato_indicador_mensal (
    data_ref DATE,
    indicador VARCHAR(50),
    valor FLOAT,
    var_mensal FLOAT,
    var_12m FLOAT,
    var_3m FLOAT,
    media_12m FLOAT,
    data_ingestao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_macro PRIMARY KEY (data_ref, indicador)
);

-- 2. Tabela de Dados Não Estruturados (Notícias/PDFs)
CREATE TABLE IF NOT EXISTS noticias (
    id SERIAL PRIMARY KEY,
    data_publicacao DATE,
    titulo TEXT,
    resumo TEXT,
    url TEXT,
    origem VARCHAR(100),
    conteudo_full BOOLEAN DEFAULT FALSE,
    embedding vector(1024),
    data_ingestao TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Tabela de Histórico de Boletins Gerados
CREATE TABLE IF NOT EXISTS historico_boletins (
    id SERIAL PRIMARY KEY,
    data_geracao TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    periodo_inicio DATE,
    periodo_fim DATE,
    indicadores TEXT,
    contexto_dados TEXT,
    contexto_noticias TEXT,
    conteudo_boletim TEXT,
    auditoria_tentativas TEXT
);
