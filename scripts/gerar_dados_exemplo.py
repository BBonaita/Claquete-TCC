"""Gera uma base SINTÉTICA no mesmo formato da MovieLens + TMDB.

Serve só para testar o código sem internet ou sem chave do TMDB.
Os filmes, avaliações e streamings são inventados: NÃO use esses
números nos resultados do TCC.

Uso:
    python scripts/gerar_dados_exemplo.py
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from recomendador.dados import PASTA_EXEMPLO  # noqa: E402

GENEROS = ["Action", "Adventure", "Animation", "Comedy", "Crime", "Drama", "Fantasy", "Horror", "Romance", "Sci-Fi", "Thriller"]
GENEROS_PT = {"Action": "Ação", "Adventure": "Aventura", "Animation": "Animação", "Comedy": "Comédia", "Crime": "Crime",
              "Drama": "Drama", "Fantasy": "Fantasia", "Horror": "Terror", "Romance": "Romance", "Sci-Fi": "Ficção científica",
              "Thriller": "Suspense"}
STREAMINGS = ["Netflix", "Amazon Prime Video", "Disney Plus", "Max", "Globoplay", "Apple TV Plus", "Paramount Plus",
              "Telecine Amazon Channel", "Looke", "Oldflix", "Universal+ Amazon Channel"]


def main(n_usuarios: int = 400, n_filmes: int = 1000, semente: int = 7) -> None:
    rng = np.random.default_rng(semente)
    k = 6
    fatores_usuarios = rng.normal(0, 1, (n_usuarios, k))
    fatores_filmes = rng.normal(0, 1, (n_filmes, k))
    vies_filme = rng.normal(0, 0.5, n_filmes)
    vies_usuario = rng.normal(0, 0.3, n_usuarios)
    popularidade = rng.zipf(1.6, n_filmes).astype(float)
    popularidade = popularidade / popularidade.sum()

    linhas = []
    for u in range(n_usuarios):
        n = int(rng.integers(25, 150))
        filmes_u = rng.choice(n_filmes, size=n, replace=False, p=popularidade * 0.7 + 0.3 / n_filmes)
        nota = 3.5 + vies_usuario[u] + vies_filme[filmes_u] + 0.35 * fatores_filmes[filmes_u] @ fatores_usuarios[u]
        nota = nota + rng.normal(0, 0.5, n)
        nota = np.clip(np.round(nota * 2) / 2, 0.5, 5.0)
        for f, r in zip(filmes_u, nota):
            linhas.append((u + 1, f + 1, float(r), 1_500_000_000))

    PASTA_EXEMPLO.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(linhas, columns=["userId", "movieId", "rating", "timestamp"]).to_csv(PASTA_EXEMPLO / "ratings.csv", index=False)

    filmes, links, tmdb = [], [], {}
    for f in range(n_filmes):
        movie_id = f + 1
        generos = "|".join(rng.choice(GENEROS, size=int(rng.integers(1, 4)), replace=False))
        ano = int(rng.integers(1970, 2025))
        filmes.append((movie_id, f"Filme de Exemplo {movie_id:04d} ({ano})", generos))
        links.append((movie_id, movie_id, 100000 + movie_id))
        n_streamings = rng.choice([0, 1, 1, 2, 3])
        streamings = sorted(rng.choice(STREAMINGS, size=n_streamings, replace=False).tolist()) if n_streamings else []
        outros = [s for s in STREAMINGS if s not in streamings]
        tmdb[str(movie_id)] = {
            "v": 2,
            "tmdb_id": 100000 + movie_id,
            "titulo": f"Filme de Exemplo {movie_id:04d}",
            "poster": None,
            "sinopse": "Sinopse fictícia, gerada para testes.",
            "generos": [GENEROS_PT[g] for g in generos.split("|")],
            "duracao": int(rng.integers(80, 170)),
            "nota_tmdb": round(float(rng.uniform(5.0, 8.8)), 1),
            "votos": int(rng.integers(50, 20000)),
            "classificacao": str(rng.choice(["L", "10", "12", "14", "16", "18"])),
            "diretores": [f"Direção Exemplo {int(rng.integers(1, 80))}"],
            "elenco": [f"Ator Exemplo {int(n)}" for n in rng.choice(300, size=5, replace=False)],
            "trailer": None,
            "streamings": streamings,
            "aluguel": sorted(rng.choice(outros, size=min(2, len(outros)), replace=False).tolist()),
            "compra": [],
        }

    pd.DataFrame(filmes, columns=["movieId", "title", "genres"]).to_csv(PASTA_EXEMPLO / "movies.csv", index=False)
    pd.DataFrame(links, columns=["movieId", "imdbId", "tmdbId"]).to_csv(PASTA_EXEMPLO / "links.csv", index=False)
    (PASTA_EXEMPLO / "tmdb_br.json").write_text(
        json.dumps({"coletado_em": "dados sintéticos", "regiao": "BR", "filmes": tmdb}, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Base de exemplo criada em {PASTA_EXEMPLO}: {len(linhas)} avaliações, {n_usuarios} usuários, {n_filmes} filmes.")


if __name__ == "__main__":
    main()
