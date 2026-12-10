"""Extração: InfoDengue e IBGE SIDRA pelas APIs públicas, com cópia local.

Cada extração grava o dado bruto em data/raw. Sem internet (ou com
--offline), o pipeline usa essa cópia, então o projeto continua reproduzível
mesmo se uma API mudar ou sair do ar.
"""

import io
import json
import urllib.request
from datetime import date

import pandas as pd

from . import config


def _baixar(url: str, timeout: int = 120) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "dengue-bauru-pipeline"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def infodengue(offline: bool = False) -> pd.DataFrame:
    """Série semanal de dengue em Bauru desde config.ANO_INICIO."""
    destino = config.DADOS_BRUTOS / "infodengue_bauru.csv"
    if not offline:
        url = config.URL_INFODENGUE.format(
            geocode=config.CODIGO_IBGE, ano_ini=config.ANO_INICIO, ano_fim=date.today().year
        )
        conteudo = _baixar(url)
        pd.read_csv(io.BytesIO(conteudo))  # valida antes de sobrescrever a cópia local
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
    return pd.read_csv(destino)


def sidra_6805(offline: bool = False) -> pd.DataFrame:
    """Tabela 6805 do Censo 2022 para Bauru, no formato longo da API do SIDRA."""
    destino = config.DADOS_BRUTOS / "sidra_6805_bauru.json"
    if not offline:
        url = config.URL_SIDRA_6805.format(geocode=config.CODIGO_IBGE, ano=config.ANO_CENSO)
        conteudo = _baixar(url)
        json.loads(conteudo)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_bytes(conteudo)
    registros = json.loads(destino.read_text(encoding="utf-8"))
    # A primeira linha da API é o dicionário de colunas
    return pd.DataFrame(registros[1:]).rename(columns=registros[0])


def sidra_csv_manual(caminho) -> pd.DataFrame:
    """Lê a Tabela 6805 baixada manualmente do site do SIDRA (formato da 2ª etapa).

    O arquivo tem 3 linhas de cabeçalho em cascata antes dos nomes das
    categorias e um rodapé com fonte, notas e legenda.
    """
    bruto = pd.read_csv(caminho, header=None, skiprows=4, dtype=str, encoding="utf-8-sig")
    cabecalho = bruto.iloc[0].tolist()
    dados = bruto.iloc[1:]
    dados = dados[dados[0].str.fullmatch(r"\d{7}", na=False)]  # só linhas de município
    dados.columns = cabecalho
    return dados.reset_index(drop=True)
