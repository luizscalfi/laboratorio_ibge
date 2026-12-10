"""Executa o pipeline completo.

  python -m dengue_bauru.pipeline              # baixa das APIs, transforma, carrega e modela
  python -m dengue_bauru.pipeline --offline    # usa as cópias em data/raw
  python -m dengue_bauru.pipeline --sem-banco  # pula a carga no PostgreSQL
"""

import argparse
import json

from . import carregar, config, extrair, modelo, transformar


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--offline", action="store_true", help="não acessa as APIs")
    p.add_argument("--sem-banco", action="store_true", help="não carrega no PostgreSQL")
    p.add_argument("--sem-modelo", action="store_true", help="não roda backtest e previsão")
    args = p.parse_args(argv)

    print("1. Extração" + (" (offline)" if args.offline else ""))
    dengue = transformar.dengue(extrair.infodengue(offline=args.offline))
    saneamento = transformar.saneamento_api(extrair.sidra_6805(offline=args.offline))
    print(f"   {len(dengue)} semanas ({dengue['data_inicio_semana'].min()} a "
          f"{dengue['data_inicio_semana'].max()}), {saneamento['total_domicilios'].iloc[0]} domicílios")

    print("2. Dados processados em data/processed")
    carregar.salvar_processados(dengue, saneamento)

    if not args.sem_banco:
        print("3. Carga no PostgreSQL (esquema estrela)")
        print(f"   {carregar.postgres(dengue, saneamento)}")

    if not args.sem_modelo:
        print("4. Modelo: backtest por ano e previsão")
        bt = modelo.backtest(dengue)
        tab = modelo.resumo(bt)
        print(tab.to_string())
        ganhos = [c for c in tab.columns if c.startswith("ganho_")]
        melhor = max(ganhos, key=lambda c: tab[c].mean()).removeprefix("ganho_")
        prev = modelo.prever(dengue, melhor)
        clima = modelo.correlacao_clima(dengue)
        bt.to_csv(config.DADOS_PROCESSADOS / "backtest.csv", index=False)
        tab.reset_index().to_csv(config.DADOS_PROCESSADOS / "backtest_resumo.csv", index=False)
        prev.to_csv(config.DADOS_PROCESSADOS / "previsao.csv", index=False)
        clima.to_csv(config.DADOS_PROCESSADOS / "correlacao_clima.csv", index=False)
        (config.DADOS_PROCESSADOS / "modelo.json").write_text(json.dumps({
            "modelo_escolhido": melhor,
            "ganho_medio_sobre_ingenua": float(tab[f"ganho_{melhor}"].mean()),
            "semanas_ignoradas_por_atraso": modelo.SEMANAS_ATRASO,
        }, indent=2), encoding="utf-8")
        print(f"   modelo escolhido: {melhor}")
        print(prev.to_string(index=False))


if __name__ == "__main__":
    main()
