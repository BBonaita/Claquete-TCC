"""Uso dos gêneros favoritos na recomendação.

Os gêneros escolhidos no primeiro acesso dão um pequeno bônus à nota
prevista dos filmes desses gêneros. Isso ajuda principalmente quem marcou
poucos filmes (o problema do "usuário novo"). É um ajuste do aplicativo:
o experimento do TCC (scripts/rodar_experimento.py) não usa esse bônus.
"""

from __future__ import annotations

import numpy as np

from .dados import Base
from .modelo import NOTA_MAX, NOTA_MIN, ModeloFatoracao

# Gêneros do app -> gêneros da MovieLens. Dorama é um tipo de série
# e não existe na MovieLens (que só tem filmes), por isso não tem par.
GENERO_APP_PARA_MOVIELENS = {
    "Ação": ["Action"],
    "Aventura": ["Adventure"],
    "Animação": ["Animation"],
    "Comédia": ["Comedy"],
    "Crime": ["Crime"],
    "Documentário": ["Documentary"],
    "Dorama": [],
    "Drama": ["Drama"],
    "Fantasia": ["Fantasy"],
    "Ficção científica": ["Sci-Fi"],
    "Romance": ["Romance"],
    "Suspense": ["Thriller", "Mystery"],
    "Terror": ["Horror"],
}
GENEROS_APP = list(GENERO_APP_PARA_MOVIELENS)


def mascara_generos(modelo: ModeloFatoracao, base: Base, generos_app: list[str]) -> np.ndarray:
    """Vetor booleano (na ordem de modelo.itens): o filme tem algum dos gêneros escolhidos?"""
    alvo = {g for nome in generos_app for g in GENERO_APP_PARA_MOVIELENS.get(nome, [])}
    if not alvo:
        return np.zeros(len(modelo.itens), dtype=bool)
    generos_filme = base.filmes["generos"].reindex(modelo.itens).fillna("")
    return np.array([bool(alvo & {g.strip() for g in str(gs).split(",")}) for gs in generos_filme])


def aplicar_bonus_generos(
    notas: np.ndarray, modelo: ModeloFatoracao, base: Base, generos_app: list[str], bonus: float = 0.3
) -> np.ndarray:
    """Soma `bonus` à nota prevista dos filmes dos gêneros favoritos (limitando a 5)."""
    if not generos_app or bonus == 0:
        return notas
    return np.clip(notas + bonus * mascara_generos(modelo, base, generos_app), NOTA_MIN, NOTA_MAX)
