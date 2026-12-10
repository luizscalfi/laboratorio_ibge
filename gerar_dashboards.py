"""Painel público: dengue e saneamento em Bauru (SP).

Execução local: streamlit run gerar_dashboards.py

Lê a visão vw_painel do PostgreSQL quando DATABASE_URL está definida e o banco
responde. Caso contrário, usa os CSVs de data/processed, gerados pelo pipeline
(python -m dengue_bauru.pipeline) e versionados no repositório.
"""

import json
import os
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

PROCESSADOS = Path(__file__).resolve().parent / "data" / "processed"
NIVEIS = {1: "Verde", 2: "Amarelo", 3: "Laranja", 4: "Vermelho"}

st.set_page_config(page_title="Dengue e Saneamento em Bauru", page_icon="🦟", layout="wide")


@st.cache_data(ttl=3600)
def carregar():
    """Retorna (semanas, saneamento, origem)."""
    url = os.environ.get("DATABASE_URL")
    if url:
        try:
            from sqlalchemy import create_engine

            engine = create_engine(url.replace("postgres://", "postgresql+psycopg://", 1)
                                      .replace("postgresql://", "postgresql+psycopg://", 1),
                                   connect_args={"connect_timeout": 5})
            semanas = pd.read_sql("SELECT * FROM vw_painel ORDER BY data_inicio_semana", engine)
            saneamento = pd.read_sql("SELECT * FROM dim_saneamento", engine)
            engine.dispose()
            return semanas, saneamento, "PostgreSQL (vw_painel)"
        except Exception as erro:  # banco fora do ar: segue com os CSVs
            origem = f"CSV do repositório (banco indisponível: {type(erro).__name__})"
    else:
        origem = "CSV do repositório"
    semanas = pd.read_csv(PROCESSADOS / "dengue_limpo.csv")
    saneamento = pd.read_csv(PROCESSADOS / "saneamento_limpo.csv")
    return semanas, saneamento, origem


@st.cache_data(ttl=3600)
def carregar_modelo():
    prev = pd.read_csv(PROCESSADOS / "previsao.csv", parse_dates=["data_inicio_semana"])
    resumo = pd.read_csv(PROCESSADOS / "backtest_resumo.csv")
    info = json.loads((PROCESSADOS / "modelo.json").read_text(encoding="utf-8"))
    return prev, resumo, info


semanas, saneamento, origem = carregar()
semanas["data_inicio_semana"] = pd.to_datetime(semanas["data_inicio_semana"])
semanas["ano"] = semanas["semana_epidemiologica"] // 100
semanas["alerta"] = semanas["nivel_alerta"].map(NIVEIS)
san = saneamento.iloc[0]
previsao, resumo_modelo, info_modelo = carregar_modelo()

# ---------------------------------------------------------------------------
# Cabeçalho e filtros
# ---------------------------------------------------------------------------
st.title("🦟 Painel Público: Dengue e Saneamento em Bauru")
st.markdown(
    "Dados semanais de dengue do **InfoDengue** (Fiocruz/FGV, a partir das notificações do "
    "Ministério da Saúde) e perfil de esgotamento sanitário do **Censo 2022 do IBGE**. "
    "O painel mostra a evolução dos casos, a sazonalidade, o clima e uma previsão para as "
    "próximas semanas."
)

anos = sorted(semanas["ano"].unique())
with st.sidebar:
    st.header("Filtros")
    ano_ini, ano_fim = st.select_slider("Período", options=anos, value=(anos[-5], anos[-1]))
    st.caption(f"Fonte dos dados: {origem}")
    st.caption(f"Última semana disponível: {semanas['data_inicio_semana'].max():%d/%m/%Y}")

periodo = semanas[semanas["ano"].between(ano_ini, ano_fim)]

# ---------------------------------------------------------------------------
# Indicadores
# ---------------------------------------------------------------------------
pop = int(periodo["populacao"].iloc[-1]) if "populacao" in periodo else None
casos = int(periodo["casos_notificados"].sum())
semanas_alerta = int((periodo["nivel_alerta"] >= 3).sum())
pct_risco = 100 * san["domicilios_risco"] / san["total_domicilios"]


def fmt(n, casas=0):
    return f"{n:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


c1, c2, c3, c4 = st.columns(4)
c1.metric("Casos notificados", fmt(casos), help=f"Soma das semanas de {ano_ini} a {ano_fim}.")
if pop:
    c2.metric("Casos / 100 mil hab.", fmt(casos * 1e5 / pop, 1),
              help=f"Incidência acumulada de {ano_ini} a {ano_fim}.")
c3.metric("Semanas em alerta alto", fmt(semanas_alerta),
          help="Nível de alerta do InfoDengue: 3 (laranja) indica transmissão sustentada; "
               "4 (vermelho), incidência acima do limiar epidêmico.")
c4.metric("Esgoto precário", f"{fmt(pct_risco, 1)}% dos domicílios",
          help=f"{fmt(san['domicilios_risco'])} domicílios com fossa rudimentar ou buraco, vala, "
               "rio/lago/córrego ou sem banheiro (Censo 2022).")
st.caption(f"Indicadores de dengue para {ano_ini}–{ano_fim}; saneamento do Censo 2022.")

st.divider()

# ---------------------------------------------------------------------------
# Evolução semanal e previsão
# ---------------------------------------------------------------------------
st.subheader("Evolução semanal dos casos e previsão")
fig = go.Figure()
fig.add_trace(go.Scatter(x=periodo["data_inicio_semana"], y=periodo["casos_notificados"],
                         name="Casos notificados", mode="lines", line=dict(color="#235789")))
recentes = periodo.tail(8)
fig.add_trace(go.Scatter(x=recentes["data_inicio_semana"], y=recentes["casos_estimados"],
                         name="Estimativa InfoDengue (atraso de notificação)", mode="lines",
                         line=dict(color="#235789", dash="dot")))
if ano_fim == anos[-1]:
    fig.add_trace(go.Scatter(x=previsao["data_inicio_semana"], y=previsao["casos_previstos"],
                             name="Previsão do modelo", mode="lines+markers",
                             line=dict(color="#e07a1f", dash="dash")))
fig.update_layout(height=380, margin=dict(t=10, b=10), legend=dict(orientation="h", y=-0.2),
                  yaxis_title="Casos por semana")
st.plotly_chart(fig, width="stretch")
ganho = info_modelo["ganho_medio_sobre_ingenua"]
st.caption(
    f"As últimas {info_modelo['semanas_ignoradas_por_atraso']} semanas ainda recebem notificações, "
    "por isso a previsão parte da última semana completa. No teste com os anos de 2016 a 2025, o "
    f"modelo ({info_modelo['modelo_escolhido'].replace('_', ' ')}) errou em média "
    f"{fmt(100 * ganho)}% menos do que repetir os casos da semana atual."
)

# ---------------------------------------------------------------------------
# Sazonalidade e clima
# ---------------------------------------------------------------------------
col_a, col_b = st.columns(2)
with col_a:
    st.subheader("Sazonalidade: casos por semana do ano")
    mapa = periodo.assign(semana=periodo["semana_epidemiologica"] % 100).pivot_table(
        index="ano", columns="semana", values="casos_notificados", aggfunc="sum")
    fig_mapa = px.imshow(mapa, aspect="auto", color_continuous_scale="Reds",
                         labels=dict(x="Semana epidemiológica", y="Ano", color="Casos"))
    fig_mapa.update_layout(height=360, margin=dict(t=10, b=10))
    st.plotly_chart(fig_mapa, width="stretch")
    st.caption("Os picos se concentram entre março e maio (semanas 10 a 20).")

with col_b:
    st.subheader("Clima e casos")
    mensal = (periodo.set_index("data_inicio_semana")
              .resample("MS")[["casos_notificados", "temperatura_media"]]
              .agg({"casos_notificados": "sum", "temperatura_media": "mean"}).reset_index())
    fig_clima = go.Figure()
    fig_clima.add_trace(go.Bar(x=mensal["data_inicio_semana"], y=mensal["casos_notificados"],
                               name="Casos no mês", marker_color="#8db6cc"))
    fig_clima.add_trace(go.Scatter(x=mensal["data_inicio_semana"], y=mensal["temperatura_media"],
                                   name="Temperatura média (°C)", yaxis="y2",
                                   line=dict(color="#c8323a")))
    fig_clima.update_layout(height=360, margin=dict(t=10, b=10),
                            yaxis=dict(title="Casos"),
                            yaxis2=dict(title="°C", overlaying="y", side="right", showgrid=False),
                            legend=dict(orientation="h", y=-0.2))
    st.plotly_chart(fig_clima, width="stretch")
    st.caption("Os casos sobem algumas semanas depois do período quente e chuvoso. Boa parte "
               "dessa relação é o ciclo anual em comum; veja a análise no README do projeto.")

# ---------------------------------------------------------------------------
# Saneamento
# ---------------------------------------------------------------------------
st.subheader("Esgotamento sanitário dos domicílios (Censo 2022)")
categorias = pd.DataFrame({
    "Tipo": ["Rede geral ou pluvial", "Fossa séptica ligada à rede", "Fossa séptica não ligada",
             "Fossa rudimentar ou buraco", "Vala", "Rio, lago ou córrego", "Outra forma",
             "Sem banheiro"],
    "Domicílios": [san[c] for c in ["rede_geral_esgoto", "fossa_ligada_rede", "fossa_nao_ligada",
                                    "fossa_rudimentar", "esgoto_vala", "esgoto_rio_lago",
                                    "esgoto_outros", "sem_banheiro"]],
}).sort_values("Domicílios")
categorias["%"] = 100 * categorias["Domicílios"] / san["total_domicilios"]
col_c, col_d = st.columns([2, 1])
with col_c:
    fig_san = px.bar(categorias, x="Domicílios", y="Tipo", orientation="h", log_x=True,
                     text=categorias["%"].map(lambda v: f"{v:.2f}%".replace(".", ",")),
                     color_discrete_sequence=["#235789"])
    fig_san.update_layout(height=340, margin=dict(t=10, b=10), xaxis_title="Domicílios (escala log)")
    st.plotly_chart(fig_san, width="stretch")
with col_d:
    st.markdown(
        f"Bauru tem **{fmt(100 * san['rede_adequada_total'] / san['total_domicilios'], 1)}%** dos "
        f"{fmt(san['total_domicilios'])} domicílios ligados à rede de esgoto. "
        f"**{fmt(san['domicilios_risco'])}** domicílios dependem de fossa rudimentar, vala, "
        "rio ou não têm banheiro: são pontos onde água parada e esgoto a céu aberto podem "
        "favorecer criadouros."
    )
    st.info(
        "O Censo dá um único retrato do município, sem variação no tempo nem por bairro. "
        "Por isso, este painel não mede o efeito do saneamento sobre a dengue: ele mostra os "
        "dois lado a lado."
    )

# ---------------------------------------------------------------------------
# Dados abertos
# ---------------------------------------------------------------------------
st.subheader("Base de dados aberta")
colunas = {
    "data_inicio_semana": "Início da semana", "semana_epidemiologica": "Semana epidemiológica",
    "casos_notificados": "Casos notificados", "casos_estimados": "Casos estimados",
    "incidencia_100k": "Incidência (100 mil hab.)", "rt": "Rt", "alerta": "Alerta",
    "temperatura_media": "Temperatura média (°C)", "umidade_media": "Umidade média (%)",
}
tabela = (periodo[list(colunas)]
          .round({"incidencia_100k": 1, "rt": 2, "temperatura_media": 1, "umidade_media": 1})
          .rename(columns=colunas).sort_values("Início da semana", ascending=False))
st.dataframe(tabela, width="stretch", hide_index=True,
             column_config={"Início da semana": st.column_config.DateColumn(format="DD/MM/YYYY")})
st.download_button("Baixar CSV do período", tabela.to_csv(index=False).encode("utf-8"),
                   file_name=f"dengue_bauru_{ano_ini}_{ano_fim}.csv", mime="text/csv")
