"""Coleta, na API do TMDB, os dados de cada filme da MovieLens usados no app:
título em português, pôster, sinopse, gêneros, duração, nota do público,
classificação indicativa no Brasil, direção, elenco, trailer e em quais
streamings ele está no Brasil (assinatura, aluguel e compra).

Os dados de "onde assistir" do TMDB são fornecidos pelo JustWatch.

Antes de rodar, crie uma conta gratuita em https://www.themoviedb.org,
gere uma chave de API (Configurações > API) e defina a variável de ambiente:

    Linux/macOS:  export TMDB_API_KEY="sua_chave"
    Windows:      set TMDB_API_KEY=sua_chave

Uso:
    python scripts/coletar_tmdb.py            # todos os filmes
    python scripts/coletar_tmdb.py --limite 200   # só os 200 mais avaliados (teste rápido)

O script salva o progresso a cada 200 filmes e, se for interrompido,
continua de onde parou quando rodado de novo.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

import pandas as pd
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from recomendador.dados import ARQUIVO_TMDB_REAL, PASTA_REAL  # noqa: E402
from recomendador.rede import usar_certificados_do_sistema  # noqa: E402

URL_FILME = "https://api.themoviedb.org/3/movie/{tmdb_id}"
REGIAO = "BR"
VERSAO = 2  # filmes coletados por uma versão antiga do script são consultados de novo

_local = threading.local()


def _sessao() -> requests.Session:
    if not hasattr(_local, "sessao"):
        _local.sessao = requests.Session()
    return _local.sessao


def consultar_filme(tmdb_id: int, chave: str) -> dict | None:
    params = {
        "language": "pt-BR",
        "append_to_response": "watch/providers,credits,videos,release_dates",
        "include_video_language": "pt,en,null",
    }
    headers = {}
    if chave.startswith("eyJ"):  # token de leitura (v4)
        headers["Authorization"] = f"Bearer {chave}"
    else:  # chave da API (v3)
        params["api_key"] = chave

    for tentativa in range(5):
        try:
            r = _sessao().get(URL_FILME.format(tmdb_id=tmdb_id), params=params, headers=headers, timeout=20)
        except requests.exceptions.SSLError:
            raise SystemExit("Erro de certificado SSL ao acessar o TMDB. Rode: python -m pip install -r requirements.txt")
        except requests.exceptions.RequestException:
            time.sleep(2**tentativa)
            continue
        if r.status_code == 200:
            break
        if r.status_code == 404:
            return None
        if r.status_code == 401:
            raise SystemExit("Chave do TMDB inválida (erro 401). Confira TMDB_API_KEY.")
        time.sleep(2**tentativa)  # 429 ou erro temporário: espera e tenta de novo
    else:
        return None

    dados = r.json()
    br = dados.get("watch/providers", {}).get("results", {}).get(REGIAO, {})
    creditos = dados.get("credits", {})
    return {
        "v": VERSAO,
        "tmdb_id": tmdb_id,
        "titulo": dados.get("title"),
        "poster": dados.get("poster_path"),
        "sinopse": dados.get("overview"),
        "generos": [g["name"] for g in dados.get("genres", [])],
        "duracao": dados.get("runtime"),
        "nota_tmdb": dados.get("vote_average"),
        "votos": dados.get("vote_count"),
        "classificacao": _classificacao_br(dados),
        "diretores": [c["name"] for c in creditos.get("crew", []) if c.get("job") == "Director"],
        "elenco": [c["name"] for c in creditos.get("cast", [])[:8]],
        "trailer": _trailer(dados),
        "streamings": sorted({p["provider_name"] for p in br.get("flatrate", [])}),
        "aluguel": sorted({p["provider_name"] for p in br.get("rent", [])}),
        "compra": sorted({p["provider_name"] for p in br.get("buy", [])}),
        "link_justwatch": br.get("link"),
    }


def _classificacao_br(dados: dict) -> str | None:
    """Classificação indicativa brasileira (L, 10, 12, 14, 16 ou 18)."""
    for pais in dados.get("release_dates", {}).get("results", []):
        if pais.get("iso_3166_1") == REGIAO:
            for lancamento in pais.get("release_dates", []):
                if lancamento.get("certification"):
                    return lancamento["certification"]
    return None


def _trailer(dados: dict) -> str | None:
    """Chave do trailer no YouTube, preferindo o dublado ou legendado em português."""
    videos = [
        v for v in dados.get("videos", {}).get("results", [])
        if v.get("site") == "YouTube" and v.get("type") == "Trailer"
    ]
    videos.sort(key=lambda v: (v.get("iso_639_1") != "pt", not v.get("official", False)))
    return videos[0]["key"] if videos else None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limite", type=int, default=None, help="coletar só os N filmes mais avaliados")
    parser.add_argument("--threads", type=int, default=8)
    args = parser.parse_args()

    usar_certificados_do_sistema()
    if not (PASTA_REAL / "links.csv").exists():
        raise SystemExit("A base MovieLens ainda não foi baixada. Rode antes: python scripts/baixar_movielens.py")
    chave = os.environ.get("TMDB_API_KEY")
    if not chave:
        raise SystemExit("Defina a variável de ambiente TMDB_API_KEY (veja o topo deste arquivo).")

    links = pd.read_csv(PASTA_REAL / "links.csv").dropna(subset=["tmdbId"])
    contagem = pd.read_csv(PASTA_REAL / "ratings.csv").groupby("movieId").size()
    links["n"] = links["movieId"].map(contagem).fillna(0)
    links = links.sort_values("n", ascending=False)
    if args.limite:
        links = links.head(args.limite)

    saida = {"coletado_em": date.today().isoformat(), "regiao": REGIAO, "fonte": "TMDB / JustWatch", "filmes": {}}
    if ARQUIVO_TMDB_REAL.exists():
        saida = json.loads(ARQUIVO_TMDB_REAL.read_text(encoding="utf-8"))
        saida["coletado_em"] = date.today().isoformat()

    pendentes = [(int(m), int(t)) for m, t in zip(links["movieId"], links["tmdbId"]) if saida["filmes"].get(str(int(m)), {}).get("v") != VERSAO]
    print(f"{len(pendentes)} filmes para consultar ({len(saida['filmes'])} já coletados).")

    def salvar() -> None:
        ARQUIVO_TMDB_REAL.write_text(json.dumps(saida, ensure_ascii=False, indent=1), encoding="utf-8")

    feitos = 0
    with ThreadPoolExecutor(max_workers=args.threads) as pool:
        futuros = {pool.submit(consultar_filme, tmdb_id, chave): movie_id for movie_id, tmdb_id in pendentes}
        for futuro in as_completed(futuros):
            movie_id = futuros[futuro]
            info = futuro.result()
            saida["filmes"][str(movie_id)] = info or {"v": VERSAO, "streamings": []}
            feitos += 1
            if feitos % 200 == 0:
                salvar()
                print(f"  {feitos}/{len(pendentes)}")
    salvar()

    com_streaming = sum(1 for f in saida["filmes"].values() if f.get("streamings"))
    print(f"Pronto: {len(saida['filmes'])} filmes salvos em {ARQUIVO_TMDB_REAL}")
    print(f"{com_streaming} estão em pelo menos um streaming de assinatura no Brasil.")


if __name__ == "__main__":
    main()
