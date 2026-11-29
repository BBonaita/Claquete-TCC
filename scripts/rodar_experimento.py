"""Roda o experimento com grupos simulados e salva tabelas e gráficos em resultados/.

Uso:
    python scripts/rodar_experimento.py
    python scripts/rodar_experimento.py --grupos 300 --k 10 --tamanhos 2 3 4 5 6
"""

import argparse
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from recomendador.agregacao import ESTRATEGIAS  # noqa: E402
from recomendador.avaliacao import resumir, rodar_experimento  # noqa: E402
from recomendador.dados import RAIZ, carregar_base_padrao  # noqa: E402

PASTA_RESULTADOS = RAIZ / "resultados"
CONDICOES = {"sem_restricao": "Sem restrição", "com_restricao": "Com restrição de streaming"}
CORES = {"sem_restricao": "#9aa5b1", "com_restricao": "#2f6fdf"}
NOMES_METRICAS = {
    "precisao@k": "Precisão@k",
    "precisao_assistivel@k": "Precisão assistível@k",
    "ndcg@k": "nDCG@k",
    "ndcg_min@k": "nDCG do membro menos contemplado",
    "assistiveis@k": "Fração assistível da lista",
}


def grafico_barras(geral, metrica: str, k: int, arquivo: Path) -> None:
    estrategias = list(ESTRATEGIAS)
    x = np.arange(len(estrategias))
    largura = 0.38
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for d, (cond, rotulo) in enumerate(CONDICOES.items()):
        valores = [geral.loc[(cond, e), metrica] for e in estrategias]
        barras = ax.bar(x + (d - 0.5) * largura, valores, largura, label=rotulo, color=CORES[cond])
        ax.bar_label(barras, fmt="%.3f", fontsize=8, padding=2)
    ax.set_xticks(x, [ESTRATEGIAS[e] for e in estrategias])
    ax.set_ylabel(NOMES_METRICAS[metrica].replace("@k", f"@{k}"))
    ax.set_ylim(0, ax.get_ylim()[1] * 1.08)
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    fig.tight_layout()
    fig.savefig(arquivo, dpi=160)
    plt.close(fig)


def grafico_por_tamanho(resumo, metrica: str, k: int, arquivo: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 4.2))
    estilos = {"media": "o", "menor_infelicidade": "s", "maioria": "^"}
    for cond, rotulo in CONDICOES.items():
        for e, nome in ESTRATEGIAS.items():
            dados = resumo[(resumo["condicao"] == cond) & (resumo["estrategia"] == e)]
            ax.plot(
                dados["tamanho_grupo"], dados[metrica], marker=estilos[e], color=CORES[cond],
                linestyle="-" if cond == "com_restricao" else "--", label=f"{nome} — {rotulo.lower()}",
            )
    ax.set_xlabel("Tamanho do grupo (pessoas)")
    ax.set_ylabel(NOMES_METRICAS[metrica].replace("@k", f"@{k}"))
    ax.set_xticks(sorted(resumo["tamanho_grupo"].unique()))
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(arquivo, dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--grupos", type=int, default=200, help="grupos sorteados por tamanho")
    parser.add_argument("--tamanhos", type=int, nargs="+", default=[2, 3, 4, 5])
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--semente", type=int, default=42)
    args = parser.parse_args()

    base = carregar_base_padrao()
    if base.exemplo:
        print("ATENÇÃO: usando a base SINTÉTICA de exemplo. Os números não servem para o TCC.\n")

    def progresso(feito, total):
        if feito % 100 == 0 or feito == total:
            print(f"  grupos avaliados: {feito}/{total}")

    resultados, info = rodar_experimento(
        base, tamanhos=tuple(args.tamanhos), n_grupos=args.grupos, k=args.k, semente=args.semente, progresso=progresso
    )
    resumo = resumir(resultados)
    metricas = list(NOMES_METRICAS)
    geral = resultados.groupby(["condicao", "estrategia"])[metricas].mean().round(4)
    desvio = resultados.groupby(["condicao", "estrategia"])[metricas].std().round(4)

    PASTA_RESULTADOS.mkdir(exist_ok=True)
    resultados.to_csv(PASTA_RESULTADOS / "resultados_por_grupo.csv", index=False)
    resumo.to_csv(PASTA_RESULTADOS / "resumo_por_tamanho.csv", index=False)
    geral.to_csv(PASTA_RESULTADOS / "resumo_geral.csv")
    desvio.to_csv(PASTA_RESULTADOS / "desvio_padrao_geral.csv")
    info.update({"parametros": vars(args), "base_sintetica": base.exemplo, "disponibilidade_coletada_em": base.coletado_em})
    (PASTA_RESULTADOS / "info_experimento.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")

    grafico_barras(geral, "precisao@k", args.k, PASTA_RESULTADOS / "grafico_precisao.png")
    grafico_barras(geral, "precisao_assistivel@k", args.k, PASTA_RESULTADOS / "grafico_precisao_assistivel.png")
    grafico_barras(geral, "ndcg_min@k", args.k, PASTA_RESULTADOS / "grafico_ndcg_menos_contemplado.png")
    grafico_barras(geral, "assistiveis@k", args.k, PASTA_RESULTADOS / "grafico_fracao_assistivel.png")
    grafico_por_tamanho(resumo, "precisao_assistivel@k", args.k, PASTA_RESULTADOS / "grafico_por_tamanho.png")

    print(f"\nRMSE do modelo individual no teste: {info['rmse_teste']:.4f}")
    print(f"Usuários elegíveis: {info['usuarios_elegiveis']} | streamings sorteados: {', '.join(info['provedores'])}\n")
    print(geral.to_string())
    print(f"\nArquivos salvos em {PASTA_RESULTADOS}")


if __name__ == "__main__":
    main()
