"""Executa o painel sem navegador (streamlit.testing) nos dois modos de dados."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "gerar_dashboards.py")


def rodar(monkeypatch, url=None):
    import streamlit as st

    st.cache_data.clear()  # o cache do painel sobrevive entre execuções no mesmo processo
    if url:
        monkeypatch.setenv("DATABASE_URL", url)
    else:
        monkeypatch.delenv("DATABASE_URL", raising=False)
    app = AppTest.from_file(APP, default_timeout=60)
    app.run()
    assert not app.exception, app.exception
    return app


def test_painel_com_csv(monkeypatch):
    app = rodar(monkeypatch)
    rotulos = [m.label for m in app.metric]
    assert rotulos == ["Casos notificados", "Casos / 100 mil hab.", "Semanas em alerta alto",
                       "Esgoto precário"]
    assert "CSV do repositório" in app.sidebar.caption[0].value


def test_painel_cai_para_csv_se_o_banco_nao_responde(monkeypatch):
    app = rodar(monkeypatch, "postgresql://usuario:senha@127.0.0.1:1/inexistente")
    assert "banco indisponível" in app.sidebar.caption[0].value


@pytest.mark.postgres
def test_painel_lendo_do_postgres(monkeypatch, tmp_path):
    pgserver = pytest.importorskip("pgserver")
    from dengue_bauru import carregar, extrair, transformar

    servidor = pgserver.get_server(tmp_path / "pg", cleanup_mode="stop")
    url = servidor.get_uri()
    dengue = transformar.dengue(extrair.infodengue(offline=True))
    saneamento = transformar.saneamento_api(extrair.sidra_6805(offline=True))
    assert carregar.postgres(dengue, saneamento, url) == {"fato": len(dengue), "vw_painel": len(dengue)}

    app = rodar(monkeypatch, url)
    assert app.sidebar.caption[0].value == "Fonte dos dados: PostgreSQL (vw_painel)"
    servidor.cleanup()
