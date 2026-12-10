"""Figuras do README, geradas a partir de data/processed.

  python -m dengue_bauru.figuras
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from . import config

DOCS = config.RAIZ / "docs"
CORES = {"ingenua": "#8a8a8a", "poisson_glm": "#235789", "gradient_boosting": "#e07a1f"}
NOMES = {"ingenua": "Ingênua (repete a semana atual)", "poisson_glm": "Regressão de Poisson",
         "gradient_boosting": "Gradient boosting (Poisson)"}


def _estilo(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)


def backtest():
    tab = pd.read_csv(config.DADOS_PROCESSADOS / "backtest_resumo.csv")
    fig, ax = plt.subplots(figsize=(7, 3.6))
    for m in ["ingenua", "gradient_boosting", "poisson_glm"]:
        ax.plot(tab["horizonte"], tab[m], marker="o", color=CORES[m], label=NOMES[m])
    ax.set(xlabel="Semanas à frente", ylabel="Erro absoluto médio (casos/semana)",
           xticks=tab["horizonte"])
    _estilo(ax)
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(DOCS / "backtest.png", dpi=160)
    plt.close(fig)


def correlacao():
    c = pd.read_csv(config.DADOS_PROCESSADOS / "correlacao_clima.csv")
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.4), sharey=True)
    for ax, var in zip(axes, ["temperatura", "umidade"], strict=True):
        d = c[c["variavel"] == var]
        ax.plot(d["defasagem_semanas"], d["spearman_bruta"], marker="o", color="#235789",
                label="Série bruta")
        ax.plot(d["defasagem_semanas"], d["spearman_sem_sazonalidade"], marker="o", color="#e07a1f",
                label="Sem o ciclo anual")
        ax.axhline(0, color="gray", lw=0.8)
        ax.set(title=f"{var.capitalize()} na semana t x casos em t+k", xlabel="k (semanas)")
        _estilo(ax)
    axes[0].set_ylabel("Correlação de Spearman")
    axes[0].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(DOCS / "correlacao_clima.png", dpi=160)
    plt.close(fig)


def main():
    DOCS.mkdir(exist_ok=True)
    backtest()
    correlacao()


if __name__ == "__main__":
    main()
