import numpy as np
import pandas as pd

from dengue_bauru import extrair, modelo, transformar


def serie():
    return transformar.dengue(extrair.infodengue(offline=True))


def test_variaveis_nao_usam_o_futuro():
    """Mudar os casos depois da origem t não pode mudar as variáveis em t."""
    s = modelo.serie_completa(serie())
    t = s.index[400]
    original = modelo.variaveis(s).loc[t]
    alterada = s.copy()
    alterada.loc[alterada.index > t, ["casos_notificados", "temperatura_media", "umidade_media"]] = 0
    pd.testing.assert_series_equal(modelo.variaveis(alterada).loc[t], original)


def test_serie_completa_descarta_semanas_com_atraso():
    d = serie()
    s = modelo.serie_completa(d)
    assert len(s) == len(d) - modelo.SEMANAS_ATRASO
    assert s[["temperatura_media", "umidade_media"]].notna().all().all()


def test_alvo_e_os_casos_h_semanas_depois():
    s = modelo.serie_completa(serie())
    base = modelo.base_horizonte(s, modelo.variaveis(s), h=3)
    t = s.index[500]
    assert base.loc[t, "alvo"] == s["casos_notificados"].iloc[503]
    assert base.loc[t, "data_alvo"] == s.index[503]


def test_previsao_tem_um_valor_positivo_por_horizonte():
    prev = modelo.prever(serie(), "poisson_glm")
    assert list(prev["horizonte"]) == list(modelo.HORIZONTES)
    assert (prev["casos_previstos"] > 0).all()
    assert np.all(np.diff(pd.to_datetime(prev["data_inicio_semana"])) == np.timedelta64(7, "D"))
