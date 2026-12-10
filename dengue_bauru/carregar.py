"""Carga: CSVs processados e modelo estrela no PostgreSQL."""

import os
from pathlib import Path

import pandas as pd
import psycopg

from . import config


def salvar_processados(dengue: pd.DataFrame, saneamento: pd.DataFrame) -> None:
    """CSVs limpos, versionados no repositório. O painel usa estes arquivos
    quando não há banco configurado."""
    config.DADOS_PROCESSADOS.mkdir(parents=True, exist_ok=True)
    dengue.to_csv(config.DADOS_PROCESSADOS / "dengue_limpo.csv", index=False)
    saneamento.to_csv(config.DADOS_PROCESSADOS / "saneamento_limpo.csv", index=False)


def url_banco() -> str:
    """DATABASE_URL, ou um PostgreSQL embutido (pgserver) para uso local."""
    if os.environ.get("DATABASE_URL"):
        return os.environ["DATABASE_URL"]
    import pgserver

    servidor = pgserver.get_server(Path(config.RAIZ / ".pgdata"), cleanup_mode="stop")
    return servidor.get_uri()


def _py(valor):
    """Converte escalares do numpy/pandas em tipos Python que o psycopg entende."""
    if valor is None or (not isinstance(valor, str) and pd.isna(valor)):
        return None
    return valor.item() if hasattr(valor, "item") else valor


def postgres(dengue: pd.DataFrame, saneamento: pd.DataFrame, url: str | None = None) -> dict:
    url = url or url_banco()
    with psycopg.connect(url) as con:
        con.execute((config.SQL / "01_schema.sql").read_text(encoding="utf-8"))

        id_local = con.execute(
            "INSERT INTO dim_localidade (codigo_ibge, municipio, uf) VALUES (%s, %s, %s) "
            "RETURNING id_localidade",
            (config.CODIGO_IBGE, config.MUNICIPIO, config.UF),
        ).fetchone()[0]

        s = saneamento.iloc[0].to_dict()
        colunas_san = [c for c in saneamento.columns if c != "codigo_ibge"]
        id_san = con.execute(
            f"INSERT INTO dim_saneamento (id_localidade, {', '.join(colunas_san)}) "
            f"VALUES (%s, {', '.join(['%s'] * len(colunas_san))}) RETURNING id_saneamento",
            (id_local, *[int(s[c]) for c in colunas_san]),
        ).fetchone()[0]

        datas = pd.to_datetime(dengue["data_inicio_semana"])
        tempo = pd.DataFrame({
            "data_inicio_semana": dengue["data_inicio_semana"],
            "semana_epidemiologica": dengue["semana_epidemiologica"],
            "ano_epidemiologico": dengue["semana_epidemiologica"] // 100,
            "semana": dengue["semana_epidemiologica"] % 100,
            # mês pela quarta-feira da semana, que define a qual mês ela pertence
            "mes": (datas + pd.Timedelta(days=3)).dt.month,
        })
        with con.cursor().copy(
            "COPY dim_tempo (data_inicio_semana, semana_epidemiologica, ano_epidemiologico, "
            "semana, mes) FROM STDIN"
        ) as copy:
            for row in tempo.itertuples(index=False):
                copy.write_row([_py(v) for v in row])
        ids_tempo = dict(con.execute("SELECT semana_epidemiologica, id_tempo FROM dim_tempo").fetchall())

        metricas = [c for c in dengue.columns
                    if c not in ("codigo_ibge", "data_inicio_semana", "semana_epidemiologica")]
        with con.cursor().copy(
            f"COPY fato_notificacao (id_tempo, id_localidade, id_saneamento, {', '.join(metricas)}) "
            "FROM STDIN"
        ) as copy:
            for row in dengue.itertuples(index=False):
                r = row._asdict()
                valores = [_py(r[c]) for c in metricas]
                copy.write_row([ids_tempo[int(r["semana_epidemiologica"])], id_local, id_san, *valores])

        n_fato, n_painel = con.execute(
            "SELECT (SELECT COUNT(*) FROM fato_notificacao), (SELECT COUNT(*) FROM vw_painel)"
        ).fetchone()
    return {"fato": n_fato, "vw_painel": n_painel}
