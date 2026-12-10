from pathlib import Path

import pandas as pd
import pytest

from dengue_bauru import config, extrair, transformar

FIXTURES = Path(__file__).parent / "fixtures"


def test_csv_manual_do_sidra_ignora_cabecalho_e_rodape():
    manual = extrair.sidra_csv_manual(FIXTURES / "sidra_6805_manual.csv")
    assert len(manual) == 1
    assert manual.loc[0, "Município"] == "Bauru (SP)"


def test_saneamento_pelo_csv_manual():
    san = transformar.saneamento_csv(extrair.sidra_csv_manual(FIXTURES / "sidra_6805_manual.csv"))
    linha = san.iloc[0]
    assert linha["codigo_ibge"] == config.CODIGO_IBGE
    assert linha["total_domicilios"] == 140033
    assert linha["rede_adequada_total"] == 135932
    # fossa rudimentar + vala + rio/lago + sem banheiro
    assert linha["domicilios_risco"] == 2157 + 24 + 114 + 9


def test_api_e_csv_manual_dao_o_mesmo_resultado():
    api = transformar.saneamento_api(extrair.sidra_6805(offline=True))
    manual = transformar.saneamento_csv(extrair.sidra_csv_manual(FIXTURES / "sidra_6805_manual.csv"))
    pd.testing.assert_frame_equal(api.reset_index(drop=True), manual.reset_index(drop=True),
                                  check_dtype=False)


def test_saneamento_rejeita_categorias_que_nao_somam_o_total():
    manual = extrair.sidra_csv_manual(FIXTURES / "sidra_6805_manual.csv")
    manual.loc[0, "Vala"] = "999"
    with pytest.raises(AssertionError, match="não somam"):
        transformar.saneamento_csv(manual)


def test_dengue_seleciona_renomeia_e_ordena():
    bruto = pd.read_csv(FIXTURES / "infodengue_amostra.csv")
    df = transformar.dengue(bruto)
    assert list(df.columns) == ["codigo_ibge", *transformar.COLUNAS_DENGUE.values()]
    assert "tweet" not in df.columns
    assert df["codigo_ibge"].eq("3506003").all()
    assert df["data_inicio_semana"].is_monotonic_increasing
    assert len(df) == len(bruto) == 118
    assert df["casos_notificados"].sum() == bruto["casos"].sum()


def test_dengue_detecta_semana_faltando():
    bruto = pd.read_csv(FIXTURES / "infodengue_amostra.csv").drop(index=10)
    with pytest.raises(AssertionError, match="semanas faltando"):
        transformar.dengue(bruto)
