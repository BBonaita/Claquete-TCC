"""Recomendação para um grupo, com ou sem restrição de disponibilidade."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .agregacao import agregar
from .dados import Base
from .modelo import ModeloFatoracao


@dataclass
class Recomendacao:
    movie_id: int
    notas_membros: list[float]  # nota prevista para cada membro, na ordem do grupo
    media_grupo: float
    streamings: frozenset[str]  # onde o filme está no Brasil
    streamings_do_grupo: frozenset[str]  # interseção com as assinaturas do grupo


def candidatos_do_grupo(
    modelo: ModeloFatoracao,
    base: Base,
    ja_vistos: set[int],
    assinaturas: set[str] | None,
    min_avaliacoes: int = 0,
    contagem: dict[int, int] | None = None,
) -> np.ndarray:
    """Posições (em modelo.itens) dos filmes que podem ser recomendados."""
    mascara = np.ones(len(modelo.itens), dtype=bool)
    for m in ja_vistos:
        pos = modelo.idx_item.get(int(m))
        if pos is not None:
            mascara[pos] = False
    if min_avaliacoes and contagem is not None:
        mascara &= np.array([contagem.get(int(m), 0) >= min_avaliacoes for m in modelo.itens])
    if assinaturas is not None:
        mascara &= np.array([base.disponivel_para(m, assinaturas) for m in modelo.itens])
    return np.flatnonzero(mascara)


def recomendar_para_grupo(
    modelo: ModeloFatoracao,
    base: Base,
    notas_previstas: list[np.ndarray],
    ja_vistos: set[int],
    estrategia: str,
    k: int = 5,
    assinaturas: set[str] | None = None,
    min_avaliacoes: int = 0,
    contagem: dict[int, int] | None = None,
) -> list[Recomendacao]:
    """`notas_previstas`: um vetor por membro (notas para todos os itens do modelo).

    `assinaturas=None` desliga a restrição de disponibilidade.
    """
    pos = candidatos_do_grupo(modelo, base, ja_vistos, assinaturas, min_avaliacoes, contagem)
    notas = np.vstack(notas_previstas)[:, pos]
    escolhidos = agregar(notas, estrategia, k)
    saida = []
    for e in escolhidos:
        movie_id = int(modelo.itens[pos[e]])
        streamings = base.streamings_do_filme(movie_id)
        saida.append(
            Recomendacao(
                movie_id=movie_id,
                notas_membros=[float(x) for x in notas[:, e]],
                media_grupo=float(notas[:, e].mean()),
                streamings=streamings,
                streamings_do_grupo=streamings & set(assinaturas or ()),
            )
        )
    return saida
