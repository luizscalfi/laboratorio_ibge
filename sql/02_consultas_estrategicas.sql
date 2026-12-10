-- Consultas estratégicas sobre o modelo estrela (etapa 4 do cronograma)

-- 1. Anos epidêmicos: total de casos, pico semanal e semanas em alerta alto
SELECT t.ano_epidemiologico                           AS ano,
       SUM(f.casos_notificados)                       AS casos,
       MAX(f.casos_notificados)                       AS pico_semanal,
       COUNT(*) FILTER (WHERE f.nivel_alerta >= 3)    AS semanas_alerta_alto,
       ROUND(SUM(f.casos_notificados) * 100000.0 / MAX(f.populacao), 1) AS incidencia_anual_100k
FROM fato_notificacao f
JOIN dim_tempo t USING (id_tempo)
GROUP BY t.ano_epidemiologico
ORDER BY casos DESC;

-- 2. Sazonalidade: participação de cada mês no total de casos
SELECT t.mes,
       SUM(f.casos_notificados)                                        AS casos,
       ROUND(100.0 * SUM(f.casos_notificados)
             / SUM(SUM(f.casos_notificados)) OVER (), 1)               AS pct_do_total,
       ROUND(AVG(f.temperatura_media), 1)                              AS temp_media,
       ROUND(AVG(f.umidade_media), 1)                                  AS umid_media
FROM fato_notificacao f
JOIN dim_tempo t USING (id_tempo)
GROUP BY t.mes
ORDER BY t.mes;

-- 3. Variação ano a ano com função de janela (LAG)
WITH anual AS (
    SELECT t.ano_epidemiologico AS ano, SUM(f.casos_notificados) AS casos
    FROM fato_notificacao f
    JOIN dim_tempo t USING (id_tempo)
    GROUP BY 1
)
SELECT ano,
       casos,
       LAG(casos) OVER (ORDER BY ano)                                    AS casos_ano_anterior,
       ROUND(100.0 * (casos - LAG(casos) OVER (ORDER BY ano))
             / NULLIF(LAG(casos) OVER (ORDER BY ano), 0), 1)             AS variacao_pct
FROM anual
ORDER BY ano;

-- 4. Clima favorável ao mosquito: casos médios 4 semanas depois de semanas
--    quentes e úmidas, comparados às demais (a defasagem cobre o ciclo do
--    mosquito e a incubação do vírus)
WITH serie AS (
    SELECT t.data_inicio_semana,
           f.temperatura_media,
           f.umidade_media,
           LEAD(f.casos_notificados, 4) OVER (ORDER BY t.data_inicio_semana) AS casos_4_semanas_depois
    FROM fato_notificacao f
    JOIN dim_tempo t USING (id_tempo)
)
SELECT CASE WHEN temperatura_media >= 24 AND umidade_media >= 70
            THEN 'quente e úmida' ELSE 'demais semanas' END   AS condicao,
       COUNT(*)                                               AS semanas,
       ROUND(AVG(casos_4_semanas_depois), 1)                  AS casos_medios_4_semanas_depois
FROM serie
WHERE temperatura_media IS NOT NULL AND casos_4_semanas_depois IS NOT NULL
GROUP BY 1;

-- 5. Perfil de saneamento (Censo 2022)
SELECT l.municipio,
       s.total_domicilios,
       ROUND(100.0 * s.rede_adequada_total / s.total_domicilios, 2) AS pct_rede_adequada,
       ROUND(100.0 * s.fossa_nao_ligada    / s.total_domicilios, 2) AS pct_fossa_septica_nao_ligada,
       ROUND(100.0 * s.domicilios_risco    / s.total_domicilios, 2) AS pct_em_risco
FROM dim_saneamento s
JOIN dim_localidade l USING (id_localidade);
