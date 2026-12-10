-- Modelo dimensional (esquema estrela) em PostgreSQL.
-- Grão da fato: uma semana epidemiológica em um município.

DROP VIEW IF EXISTS vw_painel;
DROP TABLE IF EXISTS fato_notificacao;
DROP TABLE IF EXISTS dim_tempo;
DROP TABLE IF EXISTS dim_saneamento;
DROP TABLE IF EXISTS dim_localidade;

CREATE TABLE dim_localidade (
    id_localidade SERIAL PRIMARY KEY,
    codigo_ibge   CHAR(7)      NOT NULL UNIQUE,   -- código IBGE de 7 dígitos
    municipio     VARCHAR(100) NOT NULL,
    uf            CHAR(2)      NOT NULL
);

CREATE TABLE dim_tempo (
    id_tempo              SERIAL PRIMARY KEY,
    data_inicio_semana    DATE     NOT NULL UNIQUE,
    semana_epidemiologica INTEGER  NOT NULL UNIQUE,   -- AAAASS, ex.: 202613
    ano_epidemiologico    SMALLINT NOT NULL,
    semana                SMALLINT NOT NULL CHECK (semana BETWEEN 1 AND 53),
    mes                   SMALLINT NOT NULL CHECK (mes BETWEEN 1 AND 12)
);

-- Censo 2022, Tabela 6805: domicílios particulares permanentes ocupados
CREATE TABLE dim_saneamento (
    id_saneamento       SERIAL PRIMARY KEY,
    id_localidade       INTEGER  NOT NULL REFERENCES dim_localidade,
    ano_censo           SMALLINT NOT NULL,
    total_domicilios    INTEGER  NOT NULL,
    rede_adequada_total INTEGER  NOT NULL,   -- rede geral/pluvial + fossa ligada à rede
    rede_geral_esgoto   INTEGER  NOT NULL,
    fossa_ligada_rede   INTEGER  NOT NULL,
    fossa_nao_ligada    INTEGER  NOT NULL,
    fossa_rudimentar    INTEGER  NOT NULL,
    esgoto_vala         INTEGER  NOT NULL,
    esgoto_rio_lago     INTEGER  NOT NULL,
    esgoto_outros       INTEGER  NOT NULL,
    sem_banheiro        INTEGER  NOT NULL,
    domicilios_risco    INTEGER  NOT NULL,   -- fossa rudimentar + vala + rio/lago + sem banheiro
    UNIQUE (id_localidade, ano_censo)
);

CREATE TABLE fato_notificacao (
    id_tempo            INTEGER  NOT NULL REFERENCES dim_tempo,
    id_localidade       INTEGER  NOT NULL REFERENCES dim_localidade,
    id_saneamento       INTEGER  NOT NULL REFERENCES dim_saneamento,
    casos_notificados   INTEGER  NOT NULL CHECK (casos_notificados >= 0),
    casos_estimados     NUMERIC(10, 1),
    casos_estimados_min NUMERIC(10, 1),
    casos_estimados_max NUMERIC(10, 1),
    incidencia_100k     NUMERIC(10, 3),
    rt                  NUMERIC(8, 4),
    nivel_alerta        SMALLINT NOT NULL CHECK (nivel_alerta BETWEEN 1 AND 4),
    populacao           INTEGER  NOT NULL,
    temperatura_min     NUMERIC(5, 2),
    temperatura_media   NUMERIC(5, 2),
    temperatura_max     NUMERIC(5, 2),
    umidade_min         NUMERIC(5, 2),
    umidade_media       NUMERIC(5, 2),
    umidade_max         NUMERIC(5, 2),
    PRIMARY KEY (id_tempo, id_localidade)
);

CREATE INDEX ix_fato_localidade ON fato_notificacao (id_localidade);

-- Visão consumida pelo painel. Cada chave da fato se liga à sua dimensão
-- (o painel antigo fazia ON f.id_saneamento = f.id_saneamento, uma junção
-- sempre verdadeira que multiplicava as linhas).
CREATE VIEW vw_painel AS
SELECT
    t.data_inicio_semana,
    t.semana_epidemiologica,
    t.ano_epidemiologico,
    t.mes,
    l.codigo_ibge,
    l.municipio,
    f.casos_notificados,
    f.casos_estimados,
    f.incidencia_100k,
    f.rt,
    f.nivel_alerta,
    f.populacao,
    f.temperatura_media,
    f.umidade_media,
    s.total_domicilios,
    s.rede_adequada_total,
    s.domicilios_risco
FROM fato_notificacao f
JOIN dim_tempo      t ON t.id_tempo      = f.id_tempo
JOIN dim_localidade l ON l.id_localidade = f.id_localidade
JOIN dim_saneamento s ON s.id_saneamento = f.id_saneamento;
