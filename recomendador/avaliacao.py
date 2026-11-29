"""Protocolo experimental com grupos simulados (sem participantes humanos).

1. As avaliações de cada usuário são divididas em treino (80%) e teste (20%).
2. O modelo individual é treinado só com o treino.
3. Grupos de tamanho g são sorteados entre os usuários; cada grupo recebe
   de 1 a 3 assinaturas de streaming sorteadas.
4. Candidatos = filmes que algum membro avaliou no TESTE e que nenhum membro
   avaliou no treino (o grupo "ainda não viu"). Um filme é RELEVANTE para um
   membro se ele deu nota >= 4 no teste.
5. Cada estratégia gera uma lista de k filmes em duas condições:
   - sem restrição: todos os candidatos;
   - com restrição: só candidatos disponíveis nas assinaturas do grupo.
6. Métricas por grupo (média dos membros, salvo indicação):
   - precisao@k: fração da lista que é relevante;
   - precisao_assistivel@k: fração da lista relevante E disponível ao grupo
     (o que o grupo realmente conseguiria assistir e gostaria);
   - ndcg@k: qualidade da ordem da lista, considerando todos os relevantes do membro;
   - ndcg_min@k: nDCG do membro menos contemplado (justiça dentro do grupo);
   - assistiveis@k: fração da lista disponível nas assinaturas do grupo.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from .agregacao import ESTRATEGIAS, agregar
from .dados import Base
from .modelo import ModeloFatoracao

LIMIAR_RELEVANCIA = 4.0


def dividir_treino_teste(avaliacoes: pd.DataFrame, frac_teste: float = 0.2, semente: int = 42) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Separa frac_teste das avaliações de CADA usuário para teste."""
    rng = np.random.default_rng(semente)
    sorteio = rng.random(len(avaliacoes))
    # posição relativa de cada avaliação dentro do seu usuário, em ordem aleatória
    ordem = pd.Series(sorteio, index=avaliacoes.index).groupby(avaliacoes["userId"]).rank(pct=True)
    teste = ordem <= frac_teste
    return avaliacoes[~teste].copy(), avaliacoes[teste].copy()


def precisao_at_k(lista: list[int], relevantes: set[int], k: int) -> float:
    return sum(1 for m in lista[:k] if m in relevantes) / k


def ndcg_at_k(lista: list[int], relevantes: set[int], k: int) -> float:
    if not relevantes:
        return 0.0
    dcg = sum(1.0 / np.log2(pos + 2) for pos, m in enumerate(lista[:k]) if m in relevantes)
    idcg = sum(1.0 / np.log2(pos + 2) for pos in range(min(k, len(relevantes))))
    return dcg / idcg


def sortear_grupos(usuarios: np.ndarray, tamanho: int, n_grupos: int, rng: np.random.Generator) -> list[list[int]]:
    return [sorted(rng.choice(usuarios, size=tamanho, replace=False).tolist()) for _ in range(n_grupos)]


def sortear_assinaturas(provedores: list[str], rng: np.random.Generator, minimo: int = 1, maximo: int = 3) -> set[str]:
    n = int(rng.integers(minimo, maximo + 1))
    return set(rng.choice(provedores, size=min(n, len(provedores)), replace=False).tolist())


def rodar_experimento(
    base: Base,
    tamanhos: tuple[int, ...] = (2, 3, 4, 5),
    n_grupos: int = 200,
    k: int = 5,
    semente: int = 42,
    provedores: list[str] | None = None,
    modelo_kwargs: dict | None = None,
    progresso=None,
) -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(semente)
    treino, teste = dividir_treino_teste(base.avaliacoes, semente=semente)
    modelo = ModeloFatoracao(**(modelo_kwargs or {})).treinar(treino)
    info = {"rmse_teste": modelo.rmse(teste), "n_treino": len(treino), "n_teste": len(teste)}

    vistos = treino.groupby("userId")["movieId"].apply(set).to_dict()
    teste_usuario = teste.groupby("userId")["movieId"].apply(set).to_dict()
    relevantes = teste[teste["rating"] >= LIMIAR_RELEVANCIA].groupby("userId")["movieId"].apply(set).to_dict()

    # Só entram usuários com pelo menos 2 filmes relevantes no teste
    elegiveis = np.array(sorted(u for u, r in relevantes.items() if len(r) >= 2 and u in modelo.idx_usuario))
    provedores = provedores or base.provedores[:7]
    info["usuarios_elegiveis"] = len(elegiveis)
    info["provedores"] = provedores

    linhas = []
    total = len(tamanhos) * n_grupos
    feitos = 0
    for tamanho in tamanhos:
        for g, membros in enumerate(sortear_grupos(elegiveis, tamanho, n_grupos, rng)):
            assinaturas = sortear_assinaturas(provedores, rng)
            ja_vistos = set().union(*(vistos.get(u, set()) for u in membros))
            candidatos = [
                m for m in sorted(set().union(*(teste_usuario[u] for u in membros)))
                if m not in ja_vistos and m in modelo.idx_item
            ]
            disponivel = {m: base.disponivel_para(m, assinaturas) for m in candidatos}
            notas_todos = np.vstack([modelo.prever_usuario(u) for u in membros])

            for condicao in ("sem_restricao", "com_restricao"):
                cands = candidatos if condicao == "sem_restricao" else [m for m in candidatos if disponivel[m]]
                pos = np.array([modelo.idx_item[m] for m in cands], dtype=int)
                notas = notas_todos[:, pos] if len(pos) else np.empty((len(membros), 0))
                for estrategia in ESTRATEGIAS:
                    lista = [cands[e] for e in agregar(notas, estrategia, k)]
                    prec = [precisao_at_k(lista, relevantes[u], k) for u in membros]
                    prec_ass = [precisao_at_k([m for m in lista if disponivel[m]], relevantes[u], k) for u in membros]
                    ndcg = [ndcg_at_k(lista, relevantes[u], k) for u in membros]
                    linhas.append(
                        {
                            "tamanho_grupo": tamanho,
                            "grupo": g,
                            "membros": " ".join(map(str, membros)),
                            "assinaturas": ", ".join(sorted(assinaturas)),
                            "condicao": condicao,
                            "estrategia": estrategia,
                            "n_candidatos": len(cands),
                            "tamanho_lista": len(lista),
                            "precisao@k": float(np.mean(prec)),
                            "precisao_assistivel@k": float(np.mean(prec_ass)),
                            "ndcg@k": float(np.mean(ndcg)),
                            "ndcg_min@k": float(np.min(ndcg)),
                            "assistiveis@k": sum(disponivel[m] for m in lista) / k,
                        }
                    )
            feitos += 1
            if progresso:
                progresso(feitos, total)
    return pd.DataFrame(linhas), info


def resumir(resultados: pd.DataFrame) -> pd.DataFrame:
    metricas = ["precisao@k", "precisao_assistivel@k", "ndcg@k", "ndcg_min@k", "assistiveis@k"]
    return (
        resultados.groupby(["condicao", "estrategia", "tamanho_grupo"])[metricas]
        .mean()
        .round(4)
        .reset_index()
    )
