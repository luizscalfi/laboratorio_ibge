# Dengue e saneamento em Bauru (SP)

Pipeline de dados, modelo dimensional em PostgreSQL, previsão semanal de casos e painel público
sobre dengue em Bauru. É a versão reformulada do projeto da disciplina **Laboratório de
Desenvolvimento de Banco de Dados V** (FATEC Bauru, curricularização da extensão), feito por
**Luiz Carlos Scalfi Theodoro** e **Diego Rafael de Oliveira**.

**Painel:** https://laboratorio-ibge.onrender.com (plano gratuito do Render; a primeira visita
pode levar cerca de 1 minuto para carregar)

## O que mudou em relação à entrega original

| Entrega original | Esta versão |
|---|---|
| CSVs baixados à mão do InfoDengue e do SIDRA | Extração pelas APIs, com cópia local em `data/raw` para rodar sem internet |
| 118 semanas (2024–2026) | Série completa desde 2010 (883 semanas) |
| Junção `ON f.id_saneamento = f.id_saneamento`, sempre verdadeira, que multiplicava as linhas do painel | Cada chave da fato ligada à sua dimensão, numa visão (`vw_painel`) testada |
| "Temperatura média anual" calculada sobre todo o período | Indicadores rotulados pelo período escolhido no filtro |
| Texto afirmando que o saneamento "impacta diretamente" a dengue | O painel mostra os dois lado a lado e explica por que os dados não permitem medir esse efeito |
| Painel quebra se o banco sair do ar | Lê do PostgreSQL quando há `DATABASE_URL`; senão, dos CSVs processados no repositório |
| Sem testes | 13 testes (transformação, modelo sem vazamento de dados futuros, painel com e sem banco) e CI |
| — | Previsão de 1 a 8 semanas com backtest por ano |

A fonte de casos mudou do SINAN/DATASUS (planejado na 1ª etapa) para o InfoDengue já na 2ª etapa:
o InfoDengue agrega as notificações do SINAN por semana e acrescenta clima, estimativa de atraso
de notificação e nível de alerta.

## Arquitetura

```
InfoDengue API ─┐                         ┌─ data/processed/*.csv ─┐
                ├─ extrair ─ transformar ─┤                        ├─ painel Streamlit
IBGE SIDRA API ─┘   (data/raw)  (validação)└─ PostgreSQL (estrela) ─┘   (gerar_dashboards.py)
                                                 │
                                                 └─ modelo: backtest e previsão
```

```
dengue_bauru/
  config.py       município, URLs das APIs, mapeamento das categorias do Censo
  extrair.py      APIs do InfoDengue e do SIDRA; leitor do CSV baixado no site do SIDRA
  transformar.py  seleção, tipos e validações (semanas contíguas, categorias somam o total)
  carregar.py     CSVs processados e carga no PostgreSQL com COPY
  modelo.py       variáveis, backtest por origem móvel, previsão, correlação com clima
  pipeline.py     executa tudo
  figuras.py      gráficos deste README
sql/
  01_schema.sql                esquema estrela e visão do painel
  02_consultas_estrategicas.sql  anos epidêmicos, sazonalidade, LAG, clima defasado, saneamento
gerar_dashboards.py            painel (nome mantido porque o Render inicia por ele)
tests/                         pytest; tests/fixtures traz os CSVs usados na 2ª etapa
```

### Modelo dimensional

- `fato_notificacao` — grão: uma semana epidemiológica em um município. Casos notificados,
  casos estimados (com intervalo), incidência, Rt, nível de alerta, população, temperatura e
  umidade (mínima, média e máxima).
- `dim_tempo` — início da semana, semana epidemiológica, ano, semana e mês.
- `dim_localidade` — código IBGE, município e UF.
- `dim_saneamento` — Censo 2022, Tabela 6805: domicílios por tipo de esgotamento sanitário.

## Resultados

*Números com dados até a semana epidemiológica 48 de 2026. O painel e as figuras são atualizados
toda semana; o texto abaixo, não.*

### Sazonalidade

Entre 2010 e 2026, **63% dos casos** foram notificados de março a maio. Os anos com mais casos
foram 2019 (38,4 mil), 2024 (28,2 mil), 2025 (27,5 mil) e 2023 (24,2 mil): de 2023 a 2025 a
cidade teve três epidemias grandes seguidas. O pico semanal da série foi de 3.377 casos, em 2019.

### Clima

![Correlação entre clima e casos futuros](docs/correlacao_clima.png)

A temperatura de uma semana se correlaciona com os casos de 6 a 12 semanas depois (Spearman
≈ 0,35). Mas clima e dengue seguem o mesmo ciclo anual: retirando a média de cada semana do ano,
a correlação cai para cerca de 0,05. Ou seja, um verão mais quente que o normal não anuncia, por
si só, mais casos; o que a temperatura carrega é sobretudo a informação de "em que época do ano
estamos". A umidade acima do normal aparece levemente associada a menos casos (≈ −0,16).

### Previsão de casos

Para cada semana, o modelo usa o log dos casos das últimas semanas, a tendência, a temperatura e
a umidade das últimas 8 semanas e a época do ano do alvo. As 4 semanas mais recentes ficam de fora
porque ainda recebem notificações atrasadas.

A avaliação é por origem móvel: para cada ano de 2016 a 2025, os modelos são treinados só com as
semanas anteriores e comparados à previsão ingênua (repetir os casos da semana atual).

![Erro por horizonte](docs/backtest.png)

| Semanas à frente | Ingênua | Regressão de Poisson | Gradient boosting (Poisson) |
|---:|---:|---:|---:|
| 1 | 44,0 | **35,4** (−20%) | 87,0 (+98%) |
| 2 | 76,4 | **53,2** (−30%) | 109,1 (+43%) |
| 4 | 137,2 | **92,0** (−33%) | 133,5 (−3%) |
| 8 | 241,2 | **151,9** (−37%) | 167,7 (−31%) |

*Erro absoluto médio em casos por semana. Entre parênteses, a diferença para a previsão ingênua.*

A regressão de Poisson erra em média 33% menos que a previsão ingênua nos 8 horizontes. O
gradient boosting é pior nos horizontes curtos: com poucas epidemias grandes no treino, ele não
extrapola para picos maiores do que os já vistos (em 2019, quando o pico semanal passou de 940
para 3.377 casos, o erro dele com 1 semana à frente foi de 494 casos, contra 100 da regressão).
O painel mostra a previsão da regressão de Poisson, escolhida automaticamente pelo menor erro.

### Saneamento (Censo 2022)

Dos 140.033 domicílios de Bauru, 97,1% estão ligados à rede de esgoto e 2.304 (1,6%) dependem de
fossa rudimentar, vala, rio ou não têm banheiro. O Censo dá um único número para o município, sem
variação no tempo nem por bairro, então esses dados não permitem testar se o saneamento explica a
dengue em Bauru. Para isso seriam necessários casos e saneamento por setor censitário ou uma
comparação entre vários municípios.

## Como executar

```bash
pip install -r requirements-dev.txt

python -m dengue_bauru.pipeline              # APIs -> CSVs -> PostgreSQL -> modelo
python -m dengue_bauru.pipeline --offline    # usa as cópias em data/raw
streamlit run gerar_dashboards.py

pytest -q
ruff check .
```

Sem `DATABASE_URL`, a carga usa um PostgreSQL embutido ([pgserver](https://github.com/orm011/pgserver))
em `.pgdata/`. Para usar outro banco:

```bash
export DATABASE_URL=postgresql://usuario:senha@host:5432/banco
```

## Automação

- **`testes.yml`**: a cada push, roda o linter, os testes e o pipeline contra as APIs.
- **`atualizar_dados.yml`**: toda segunda-feira às 6h (Brasília), baixa as semanas novas, refaz o
  backtest, a previsão e as figuras, roda os testes e versiona `data/` e `docs/`. O commit dispara
  um novo deploy do painel no Render. Também pode ser executado à mão na aba Actions. Se uma API
  mudar de formato, as validações falham, nada é versionado e o GitHub avisa por e-mail.

## Fontes

- **InfoDengue** (Fiocruz e FGV): série semanal por município, a partir das notificações do
  SINAN, com dados climáticos e estimativas de atraso. https://info.dengue.mat.br
- **IBGE, Censo Demográfico 2022, Tabela 6805**: domicílios particulares permanentes ocupados por
  tipo de esgotamento sanitário. https://sidra.ibge.gov.br/tabela/6805
