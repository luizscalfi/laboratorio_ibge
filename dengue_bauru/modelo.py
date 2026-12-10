"""Previsão semanal de casos de dengue em Bauru, 1 a 8 semanas à frente.

Para cada semana de origem t (a última com dados completos), as variáveis são:
  - log dos casos em t, t-1, t-2, t-3 e a média de t-4 a t-7
  - temperatura e umidade médias de t-3 a t, e de t-7 a t-4 (o clima age com
    atraso: ciclo do mosquito mais incubação do vírus)
  - seno e cosseno da semana do ano do alvo (sazonalidade)
O alvo é o número de casos em t+h.

Avaliação por origem móvel (backtest): para cada ano de teste, o modelo é
treinado só com semanas anteriores a ele e comparado à previsão ingênua
("as próximas semanas terão os mesmos casos desta").
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import PoissonRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

HORIZONTES = range(1, 9)
SEMANAS_ATRASO = 4  # semanas mais recentes ainda incompletas por atraso de notificação
ANOS_TESTE = range(2016, 2026)


def modelos():
    return {
        "poisson_glm": make_pipeline(StandardScaler(), PoissonRegressor(alpha=1e-3, max_iter=1000)),
        "gradient_boosting": HistGradientBoostingRegressor(
            loss="poisson", max_iter=300, learning_rate=0.05, max_leaf_nodes=15,
            min_samples_leaf=20, random_state=42),
    }


def serie_completa(dengue: pd.DataFrame) -> pd.DataFrame:
    """Série semanal sem as últimas semanas incompletas e com clima interpolado."""
    s = dengue[["data_inicio_semana", "casos_notificados", "temperatura_media", "umidade_media"]].copy()
    s["data_inicio_semana"] = pd.to_datetime(s["data_inicio_semana"])
    s = s.set_index("data_inicio_semana").sort_index()
    s[["temperatura_media", "umidade_media"]] = (
        s[["temperatura_media", "umidade_media"]].interpolate(limit_direction="both"))
    return s.iloc[:-SEMANAS_ATRASO]


def variaveis(s: pd.DataFrame) -> pd.DataFrame:
    """Uma linha por semana de origem t, só com informação disponível em t."""
    log_casos = np.log1p(s["casos_notificados"])
    x = pd.DataFrame(index=s.index)
    for k in range(4):
        x[f"log_casos_t{k}"] = log_casos.shift(k)
    x["log_casos_t4_7"] = log_casos.shift(4).rolling(4).mean()
    x["tendencia"] = x["log_casos_t0"] - x["log_casos_t3"]
    for col, nome in [("temperatura_media", "temp"), ("umidade_media", "umid")]:
        x[f"{nome}_t0_3"] = s[col].rolling(4).mean()
        x[f"{nome}_t4_7"] = s[col].shift(4).rolling(4).mean()
    return x


def base_horizonte(s: pd.DataFrame, x: pd.DataFrame, h: int) -> pd.DataFrame:
    base = x.copy()
    data_alvo = base.index + pd.Timedelta(weeks=h)
    semana = data_alvo.isocalendar().week.to_numpy().astype(float)
    base["sen_semana"] = np.sin(2 * np.pi * semana / 52.18)
    base["cos_semana"] = np.cos(2 * np.pi * semana / 52.18)
    base["alvo"] = s["casos_notificados"].shift(-h)
    base["data_alvo"] = data_alvo
    base["ingenua"] = s["casos_notificados"]
    return base


def backtest(dengue: pd.DataFrame) -> pd.DataFrame:
    """Erro absoluto médio por ano de teste, horizonte e modelo."""
    s = serie_completa(dengue)
    x = variaveis(s)
    linhas = []
    for h in HORIZONTES:
        base = base_horizonte(s, x, h).dropna()
        cols = [c for c in base.columns if c not in ("alvo", "data_alvo", "ingenua")]
        for ano in ANOS_TESTE:
            treino = base[base["data_alvo"].dt.year < ano]
            teste = base[base["data_alvo"].dt.year == ano]
            # o treino termina h semanas antes do início do teste: nenhum alvo de
            # treino é posterior à primeira origem de teste
            treino = treino[treino["data_alvo"] < teste.index.min()]
            if teste.empty:
                continue
            prev = {"ingenua": teste["ingenua"].to_numpy()}
            for nome, m in modelos().items():
                prev[nome] = m.fit(treino[cols], treino["alvo"]).predict(teste[cols])
            for nome, p in prev.items():
                linhas.append({"horizonte": h, "ano": ano, "modelo": nome, "semanas": len(teste),
                               "mae": float(np.mean(np.abs(teste["alvo"] - p))),
                               "casos_ano": int(teste["alvo"].sum())})
    return pd.DataFrame(linhas)


def resumo(bt: pd.DataFrame) -> pd.DataFrame:
    """MAE médio ponderado por semanas e ganho sobre a previsão ingênua."""
    agg = (bt.assign(erro_total=bt["mae"] * bt["semanas"])
             .groupby(["horizonte", "modelo"])[["erro_total", "semanas"]].sum())
    agg["mae"] = agg["erro_total"] / agg["semanas"]
    tab = agg["mae"].unstack("modelo")
    for m in tab.columns.drop("ingenua"):
        tab[f"ganho_{m}"] = 1 - tab[m] / tab["ingenua"]
    return tab.round(3)


def prever(dengue: pd.DataFrame, modelo: str) -> pd.DataFrame:
    """Previsão a partir da última semana completa, treinando com toda a série."""
    s = serie_completa(dengue)
    x = variaveis(s)
    origem = s.index.max()
    saida = []
    for h in HORIZONTES:
        base = base_horizonte(s, x, h)
        treino = base.dropna()
        cols = [c for c in base.columns if c not in ("alvo", "data_alvo", "ingenua")]
        m = modelos()[modelo].fit(treino[cols], treino["alvo"])
        p = float(m.predict(base.loc[[origem], cols])[0])
        saida.append({"origem": origem.date(), "horizonte": h,
                      "data_inicio_semana": (origem + pd.Timedelta(weeks=h)).date(),
                      "casos_previstos": round(p, 1), "modelo": modelo})
    return pd.DataFrame(saida)


def correlacao_clima(dengue: pd.DataFrame, defasagens=range(0, 13)) -> pd.DataFrame:
    """Correlação de Spearman entre o clima da semana t e os casos em t+k.

    Também calcula a versão sem sazonalidade (desvios em relação à média de
    cada semana do ano), porque clima e dengue seguem o mesmo ciclo anual e a
    correlação bruta mistura os dois efeitos.
    """
    s = serie_completa(dengue)
    semana = s.index.isocalendar().week.clip(upper=52)
    anomalia = s.groupby(semana.to_numpy()).transform(lambda c: c - c.mean())
    log_casos = np.log1p(s["casos_notificados"])
    anom_casos = log_casos - log_casos.groupby(semana.to_numpy()).transform("mean")
    linhas = []
    for k in defasagens:
        for col, nome in [("temperatura_media", "temperatura"), ("umidade_media", "umidade")]:
            linhas.append({
                "variavel": nome, "defasagem_semanas": k,
                "spearman_bruta": s[col].corr(log_casos.shift(-k), method="spearman"),
                "spearman_sem_sazonalidade": anomalia[col].corr(anom_casos.shift(-k), method="spearman"),
            })
    return pd.DataFrame(linhas).round(3)
