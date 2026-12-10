"""Transformação: limpeza, padronização de nomes e validação."""

import pandas as pd

from . import config

# Colunas do InfoDengue mantidas e o nome no banco. As demais (tweet, ids
# concatenados, versão do modelo, estimativas de casos prováveis quase sempre
# vazias) ficam de fora, como na 2ª etapa.
COLUNAS_DENGUE = {
    "data_iniSE": "data_inicio_semana",
    "SE": "semana_epidemiologica",
    "casos": "casos_notificados",
    "casos_est": "casos_estimados",
    "casos_est_min": "casos_estimados_min",
    "casos_est_max": "casos_estimados_max",
    "p_inc100k": "incidencia_100k",
    "Rt": "rt",
    "nivel": "nivel_alerta",
    "pop": "populacao",
    "tempmin": "temperatura_min",
    "tempmed": "temperatura_media",
    "tempmax": "temperatura_max",
    "umidmin": "umidade_min",
    "umidmed": "umidade_media",
    "umidmax": "umidade_max",
}


def dengue(bruto: pd.DataFrame) -> pd.DataFrame:
    df = bruto[list(COLUNAS_DENGUE)].rename(columns=COLUNAS_DENGUE)
    df["data_inicio_semana"] = pd.to_datetime(df["data_inicio_semana"]).dt.date
    df["semana_epidemiologica"] = df["semana_epidemiologica"].astype(int)
    df["casos_notificados"] = df["casos_notificados"].astype(int)
    df["nivel_alerta"] = df["nivel_alerta"].astype(int)
    df["populacao"] = df["populacao"].astype(int)
    df.insert(0, "codigo_ibge", config.CODIGO_IBGE)
    df = df.sort_values("data_inicio_semana").reset_index(drop=True)

    # Validações: uma linha por semana, sem casos negativos, semanas contíguas
    assert df["semana_epidemiologica"].is_unique, "semana epidemiológica repetida"
    assert (df["casos_notificados"] >= 0).all(), "casos negativos"
    saltos = pd.to_datetime(df["data_inicio_semana"]).diff().dt.days.dropna()
    assert (saltos == 7).all(), "semanas faltando na série"
    return df


def saneamento_api(longo: pd.DataFrame) -> pd.DataFrame:
    """Converte a resposta longa da API do SIDRA em uma linha por município."""
    df = longo.rename(columns={
        "Município (Código)": "codigo_ibge",
        "Tipo de esgotamento sanitário (Código)": "categoria",
        "Valor": "valor",
    })
    df = df[df["categoria"].isin(config.CATEGORIAS_ESGOTO)]
    largo = (
        df.assign(coluna=df["categoria"].map(config.CATEGORIAS_ESGOTO),
                  valor=pd.to_numeric(df["valor"].replace("-", "0")))
        .pivot(index="codigo_ibge", columns="coluna", values="valor")
        .reset_index()
    )
    return _finalizar_saneamento(largo)


def saneamento_csv(manual: pd.DataFrame) -> pd.DataFrame:
    """Mesma saída de saneamento_api, a partir do CSV baixado no site."""
    df = manual.rename(columns={"Cód.": "codigo_ibge", **config.COLUNAS_CSV_SIDRA})
    df = df[["codigo_ibge", *config.COLUNAS_CSV_SIDRA.values()]]
    for col in config.COLUNAS_CSV_SIDRA.values():
        df[col] = pd.to_numeric(df[col].replace("-", "0"))
    return _finalizar_saneamento(df)


def _finalizar_saneamento(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns.name = None
    df["codigo_ibge"] = df["codigo_ibge"].astype(str)
    df.insert(1, "ano_censo", config.ANO_CENSO)
    for col in config.CATEGORIAS_ESGOTO.values():
        df[col] = df[col].astype(int)
    # As categorias detalhadas somam o total (as duas primeiras de "rede adequada"
    # são subtotais e não entram na soma)
    detalhe = ["rede_geral_esgoto", "fossa_ligada_rede", "fossa_nao_ligada", "fossa_rudimentar",
               "esgoto_vala", "esgoto_rio_lago", "esgoto_outros", "sem_banheiro"]
    assert (df[detalhe].sum(axis=1) == df["total_domicilios"]).all(), "categorias não somam o total"
    assert (df["rede_geral_esgoto"] + df["fossa_ligada_rede"] == df["rede_adequada_total"]).all()
    # Domicílios sem ligação à rede em condição precária: fossa rudimentar, vala,
    # rio/lago e sem banheiro (mesma definição do painel original). Fossa séptica
    # não ligada e "outra forma" ficam fora por não serem necessariamente precárias.
    df["domicilios_risco"] = df[["fossa_rudimentar", "esgoto_vala", "esgoto_rio_lago",
                                 "sem_banheiro"]].sum(axis=1)
    return df[["codigo_ibge", "ano_censo", *config.CATEGORIAS_ESGOTO.values(), "domicilios_risco"]]
