"""Testes estatísticos do experimento, a partir de resultados/resultados_por_grupo.csv.

Uso (depois de rodar scripts/rodar_experimento.py):
    python scripts/testes_estatisticos.py

- Wilcoxon pareado: com restrição x sem restrição, por estratégia (mesmos grupos).
- Friedman: compara as três estratégias dentro de cada condição.
"""

import sys
from pathlib import Path

import pandas as pd
from scipy.stats import friedmanchisquare, wilcoxon

RAIZ = Path(__file__).resolve().parent.parent
ARQ = RAIZ / "resultados" / "resultados_por_grupo.csv"
ESTRATEGIAS = ["media", "menor_infelicidade", "maioria"]


def main() -> None:
    if not ARQ.exists():
        sys.exit("Rode antes: python scripts/rodar_experimento.py")
    r = pd.read_csv(ARQ)
    chave = ["tamanho_grupo", "grupo"]
    linhas = []
    print("Wilcoxon pareado (com x sem restrição) - precisão assistível@k")
    for e in ESTRATEGIAS:
        d = r[r["estrategia"] == e].pivot_table(index=chave, columns="condicao", values="precisao_assistivel@k")
        dif = d["com_restricao"] - d["sem_restricao"]
        p = wilcoxon(d["com_restricao"], d["sem_restricao"]).pvalue
        print(f"  {e:20s} p = {p:.2e} | melhorou em {(dif > 0).mean():.1%} | igual em {(dif == 0).mean():.1%} | piorou em {(dif < 0).mean():.1%}")
        linhas.append({"teste": "wilcoxon", "metrica": "precisao_assistivel@k", "estrategia": e, "p": p,
                       "melhorou": (dif > 0).mean(), "igual": (dif == 0).mean(), "piorou": (dif < 0).mean()})
    for metrica in ["precisao_assistivel@k", "ndcg_min@k"]:
        print(f"Friedman entre as estratégias - {metrica}")
        for cond in ["sem_restricao", "com_restricao"]:
            d = r[r["condicao"] == cond].pivot_table(index=chave, columns="estrategia", values=metrica)[ESTRATEGIAS]
            p = friedmanchisquare(*[d[e] for e in ESTRATEGIAS]).pvalue
            medias = d.mean()
            print(f"  {cond:15s} p = {p:.4f} | maior diferença entre médias = {medias.max() - medias.min():.4f}")
            linhas.append({"teste": "friedman", "metrica": metrica, "condicao": cond, "p": p,
                           "maior_diferenca": medias.max() - medias.min()})
    pd.DataFrame(linhas).to_csv(RAIZ / "resultados" / "testes_estatisticos.csv", index=False)
    print("\nSalvo em resultados/testes_estatisticos.csv")


if __name__ == "__main__":
    main()
