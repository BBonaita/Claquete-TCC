"""Estratégias de agregação de preferências para grupos (Masthoff, 2011).

Todas recebem uma matriz `notas` (membros × filmes candidatos) com as notas
previstas de cada membro e devolvem as posições dos k filmes escolhidos,
do melhor para o pior.
"""

from __future__ import annotations

import numpy as np

ESTRATEGIAS = {
    "media": "Média",
    "menor_infelicidade": "Menor infelicidade",
    "maioria": "Maioria (votação)",
}

DESCRICOES = {
    "media": "Escolhe os filmes com a maior nota média prevista entre os membros do grupo.",
    "menor_infelicidade": (
        "Escolhe os filmes cuja menor nota prevista no grupo é a mais alta, "
        "evitando que alguém fique muito insatisfeito."
    ),
    "maioria": (
        "A cada rodada, cada pessoa vota no filme favorito que ainda não foi escolhido; "
        "o mais votado entra na lista (empate: maior média)."
    ),
}


def _ordenar(principal: np.ndarray, desempate: np.ndarray, k: int) -> np.ndarray:
    # np.lexsort usa a última chave como principal; o sinal negativo ordena do maior para o menor
    return np.lexsort((-desempate, -principal))[:k]


def media(notas: np.ndarray, k: int) -> np.ndarray:
    m = notas.mean(axis=0)
    return _ordenar(m, m, k)


def menor_infelicidade(notas: np.ndarray, k: int) -> np.ndarray:
    return _ordenar(notas.min(axis=0), notas.mean(axis=0), k)


def maioria(notas: np.ndarray, k: int) -> np.ndarray:
    n_membros, n_filmes = notas.shape
    k = min(k, n_filmes)
    m = notas.mean(axis=0)
    disponiveis = np.ones(n_filmes, dtype=bool)
    escolhidos: list[int] = []
    for _ in range(k):
        mascara = np.where(disponiveis, notas, -np.inf)
        votos = np.bincount(mascara.argmax(axis=1), minlength=n_filmes).astype(float)
        votos[~disponiveis] = -1
        vencedor = int(_ordenar(votos, np.where(disponiveis, m, -np.inf), 1)[0])
        escolhidos.append(vencedor)
        disponiveis[vencedor] = False
    return np.array(escolhidos, dtype=int)


FUNCOES = {"media": media, "menor_infelicidade": menor_infelicidade, "maioria": maioria}


def agregar(notas: np.ndarray, estrategia: str, k: int) -> np.ndarray:
    if notas.ndim != 2:
        raise ValueError("`notas` deve ser uma matriz membros × filmes")
    if notas.shape[1] == 0:
        return np.array([], dtype=int)
    return FUNCOES[estrategia](notas, k)
