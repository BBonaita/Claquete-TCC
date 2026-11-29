"""Carregamento e integração das bases MovieLens e TMDB.

Estrutura esperada em disco:

    data/movielens/ratings.csv, movies.csv, links.csv   (base real)
    data/tmdb_br.json                                    (gerado por scripts/coletar_tmdb.py)

    data/exemplo/...                                     (base sintética para testes,
                                                          gerada por scripts/gerar_dados_exemplo.py)
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

RAIZ = Path(__file__).resolve().parent.parent
PASTA_DADOS = RAIZ / "data"
PASTA_REAL = PASTA_DADOS / "movielens"
ARQUIVO_TMDB_REAL = PASTA_DADOS / "tmdb_br.json"
PASTA_EXEMPLO = PASTA_DADOS / "exemplo"

# Nomes que o TMDB/JustWatch usa para variações do mesmo serviço (ex.: plano com anúncios).
# A chave é um trecho do nome em minúsculas; o valor é o nome padronizado.
PADRONIZACAO_PROVEDORES = {
    "netflix": "Netflix",
    "amazon prime": "Prime Video",
    "prime video": "Prime Video",
    "disney": "Disney+",
    "hbo max": "Max",
    "max": "Max",
    "globoplay": "Globoplay",
    "apple tv": "Apple TV+",
    "paramount": "Paramount+",
    "mubi": "MUBI",
    "claro": "Claro tv+",
    "crunchyroll": "Crunchyroll",
}


# Gêneros da MovieLens em português (usados quando o TMDB não traz os gêneros)
GENEROS_PT = {
    "Action": "Ação", "Adventure": "Aventura", "Animation": "Animação", "Children": "Infantil",
    "Comedy": "Comédia", "Crime": "Crime", "Documentary": "Documentário", "Drama": "Drama",
    "Fantasy": "Fantasia", "Film-Noir": "Noir", "Horror": "Terror", "IMAX": "IMAX", "Musical": "Musical",
    "Mystery": "Mistério", "Romance": "Romance", "Sci-Fi": "Ficção científica", "Thriller": "Suspense",
    "War": "Guerra", "Western": "Faroeste",
}


def generos_em_portugues(generos_ml: str) -> list[str]:
    return [GENEROS_PT.get(g.strip(), g.strip()) for g in str(generos_ml).split(",") if g.strip() and g.strip() != "(no genres listed)"]


def padronizar_provedor(nome: str) -> str:
    """Agrupa variações de nome do mesmo serviço de streaming."""
    minusculo = nome.lower()
    for trecho, padrao in PADRONIZACAO_PROVEDORES.items():
        if re.search(rf"\b{re.escape(trecho)}", minusculo):
            return padrao
    return nome


@dataclass
class Base:
    """Tudo o que o sistema precisa saber sobre filmes, avaliações e disponibilidade."""

    avaliacoes: pd.DataFrame  # userId, movieId, rating
    filmes: pd.DataFrame  # índice movieId; colunas titulo, ano, generos, poster, sinopse
    disponibilidade: dict[int, frozenset[str]]  # movieId -> streamings de assinatura no Brasil
    coletado_em: str | None = None
    exemplo: bool = False
    provedores: list[str] = field(default_factory=list)
    detalhes: dict[int, dict] = field(default_factory=dict)  # movieId -> dados extras do TMDB

    def detalhes_do_filme(self, movie_id: int) -> dict:
        return self.detalhes.get(int(movie_id), {})

    def streamings_do_filme(self, movie_id: int) -> frozenset[str]:
        return self.disponibilidade.get(int(movie_id), frozenset())

    def disponivel_para(self, movie_id: int, assinaturas: set[str] | frozenset[str]) -> bool:
        return bool(self.streamings_do_filme(movie_id) & set(assinaturas))


ARTIGOS = r"The|A|An|Les|La|Le|L'|Il|Das|Der|Die|El|Los|Las|Lo|O|Os|As|Un|Une|Det|Den|De"


def _desinverter_artigo(titulo: str) -> str:
    """A MovieLens escreve "Avengers, The": volta para "The Avengers"."""
    m = re.match(rf"^(.*), ({ARTIGOS})(\s*\(.*\))?$", titulo)
    if not m:
        return titulo
    artigo = m.group(2)
    juntar = "" if artigo.endswith("'") else " "
    return f"{artigo}{juntar}{m.group(1)}{m.group(3) or ''}"


def _separar_titulo_ano(titulo: str) -> tuple[str, int | None]:
    m = re.match(r"^(.*?)\s*\((\d{4})\)\s*$", titulo)
    if m:
        return _desinverter_artigo(m.group(1)), int(m.group(2))
    return _desinverter_artigo(titulo), None


def carregar_base(pasta_movielens: Path, arquivo_tmdb: Path, exemplo: bool = False) -> Base:
    avaliacoes = pd.read_csv(pasta_movielens / "ratings.csv", usecols=["userId", "movieId", "rating"])
    filmes = pd.read_csv(pasta_movielens / "movies.csv")
    links = pd.read_csv(pasta_movielens / "links.csv")

    titulo_ano = filmes["title"].apply(_separar_titulo_ano)
    filmes["titulo"] = [t for t, _ in titulo_ano]
    filmes["titulo_original"] = filmes["titulo"]  # nome da MovieLens (geralmente em inglês)
    filmes["ano"] = [a for _, a in titulo_ano]
    filmes["generos"] = filmes["genres"].str.replace("|", ", ", regex=False)
    filmes = filmes.merge(links[["movieId", "tmdbId"]], on="movieId", how="left")
    filmes["poster"] = None
    filmes["sinopse"] = None
    filmes = filmes.set_index("movieId")

    disponibilidade: dict[int, frozenset[str]] = {}
    detalhes: dict[int, dict] = {}
    coletado_em = None
    if arquivo_tmdb.exists():
        dados_tmdb = json.loads(arquivo_tmdb.read_text(encoding="utf-8"))
        coletado_em = dados_tmdb.get("coletado_em")
        for chave, info in dados_tmdb.get("filmes", {}).items():
            movie_id = int(chave)
            if movie_id not in filmes.index:
                continue
            streamings = frozenset(padronizar_provedor(p) for p in info.get("streamings", []))
            if streamings:
                disponibilidade[movie_id] = streamings
            # Título em português e pôster, quando o TMDB tiver
            if info.get("titulo"):
                filmes.at[movie_id, "titulo"] = info["titulo"]
            if info.get("poster"):
                filmes.at[movie_id, "poster"] = info["poster"]
            if info.get("sinopse"):
                filmes.at[movie_id, "sinopse"] = info["sinopse"]
            detalhes[movie_id] = info

    contagem: dict[str, int] = {}
    for streamings in disponibilidade.values():
        for s in streamings:
            contagem[s] = contagem.get(s, 0) + 1
    provedores = sorted(contagem, key=lambda s: -contagem[s])

    return Base(
        avaliacoes=avaliacoes,
        filmes=filmes[["titulo", "titulo_original", "ano", "generos", "tmdbId", "poster", "sinopse"]],
        disponibilidade=disponibilidade,
        coletado_em=coletado_em,
        exemplo=exemplo,
        provedores=provedores,
        detalhes=detalhes,
    )


def carregar_base_padrao() -> Base:
    """Usa a base real se ela existir; senão, a base de exemplo."""
    if (PASTA_REAL / "ratings.csv").exists():
        return carregar_base(PASTA_REAL, ARQUIVO_TMDB_REAL, exemplo=False)
    if (PASTA_EXEMPLO / "ratings.csv").exists():
        return carregar_base(PASTA_EXEMPLO, PASTA_EXEMPLO / "tmdb_br.json", exemplo=True)
    raise FileNotFoundError(
        "Nenhuma base encontrada. Rode `python scripts/baixar_movielens.py` "
        "(base real) ou `python scripts/gerar_dados_exemplo.py` (base de teste)."
    )
