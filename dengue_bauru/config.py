"""Parâmetros do projeto: município, fontes e caminhos."""

from pathlib import Path

CODIGO_IBGE = "3506003"  # Bauru (SP), 7 dígitos
MUNICIPIO = "Bauru"
UF = "SP"

ANO_INICIO = 2010  # início da série disponível no InfoDengue para Bauru
ANO_CENSO = 2022

# InfoDengue (Fiocruz/FGV): série semanal de casos notificados, estimativas e clima
URL_INFODENGUE = (
    "https://info.dengue.mat.br/api/alertcity"
    "?geocode={geocode}&disease=dengue&format=csv"
    "&ew_start=1&ew_end=53&ey_start={ano_ini}&ey_end={ano_fim}"
)

# IBGE SIDRA, Censo 2022, Tabela 6805: domicílios por tipo de esgotamento sanitário
URL_SIDRA_6805 = (
    "https://apisidra.ibge.gov.br/values/t/6805/n6/{geocode}/v/allxp/p/{ano}/c11558/all"
)

# Categorias da classificação c11558 (tipo de esgotamento sanitário) e o nome da
# coluna no banco, seguindo a DDL da 2ª etapa do projeto
CATEGORIAS_ESGOTO = {
    "46292": "total_domicilios",      # Total
    "46290": "rede_adequada_total",   # Rede geral, rede pluvial ou fossa ligada à rede
    "72110": "rede_geral_esgoto",     # Rede geral ou pluvial
    "72111": "fossa_ligada_rede",     # Fossa séptica ou fossa filtro ligada à rede
    "72112": "fossa_nao_ligada",      # Fossa séptica ou fossa filtro não ligada à rede
    "72113": "fossa_rudimentar",      # Fossa rudimentar ou buraco
    "92858": "esgoto_vala",           # Vala
    "72114": "esgoto_rio_lago",       # Rio, lago, córrego ou mar
    "72115": "esgoto_outros",         # Outra forma
    "92861": "sem_banheiro",          # Não tinham banheiro nem sanitário
}

# Mesmo agrupamento das colunas do CSV baixado manualmente do SIDRA
COLUNAS_CSV_SIDRA = {
    "Total": "total_domicilios",
    "Rede geral, rede pluvial ou fossa ligada à rede": "rede_adequada_total",
    "Rede geral ou pluvial": "rede_geral_esgoto",
    "Fossa séptica ou fossa filtro ligada à rede": "fossa_ligada_rede",
    "Fossa séptica ou fossa filtro não ligada à rede": "fossa_nao_ligada",
    "Fossa rudimentar ou buraco": "fossa_rudimentar",
    "Vala": "esgoto_vala",
    "Rio, lago, córrego ou mar": "esgoto_rio_lago",
    "Outra forma": "esgoto_outros",
    "Não tinham banheiro nem sanitário": "sem_banheiro",
}

RAIZ = Path(__file__).resolve().parent.parent
DADOS_BRUTOS = RAIZ / "data" / "raw"
DADOS_PROCESSADOS = RAIZ / "data" / "processed"
SQL = RAIZ / "sql"
