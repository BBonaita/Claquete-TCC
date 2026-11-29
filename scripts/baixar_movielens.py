"""Baixa a base MovieLens "latest-small" (cerca de 100 mil avaliações) do GroupLens.

Uso:
    python scripts/baixar_movielens.py

Se o download der erro (por exemplo, de certificado SSL), baixe o arquivo pelo
navegador neste endereço e passe o caminho dele para o script:

    https://files.grouplens.org/datasets/movielens/ml-latest-small.zip

    python scripts/baixar_movielens.py --arquivo "C:\\Users\\SeuNome\\Downloads\\ml-latest-small.zip"
"""

import argparse
import io
import shutil
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from recomendador.dados import PASTA_REAL  # noqa: E402
from recomendador.rede import usar_certificados_do_sistema  # noqa: E402

URL = "https://files.grouplens.org/datasets/movielens/ml-latest-small.zip"
ARQUIVOS = ["ratings.csv", "movies.csv", "links.csv", "README.txt"]


def baixar() -> bytes:
    usar_certificados_do_sistema()
    import requests

    print(f"Baixando {URL} ...")
    try:
        resposta = requests.get(URL, timeout=120)
        resposta.raise_for_status()
    except requests.exceptions.SSLError:
        raise SystemExit(
            "\nNão foi possível confirmar o certificado de segurança do site (erro SSL).\n"
            "Isso costuma acontecer por causa do antivírus ou da rede. Faça o download pelo navegador:\n"
            f"  1. Abra {URL}\n"
            "  2. Depois rode:  python scripts\\baixar_movielens.py --arquivo \"CAMINHO\\ml-latest-small.zip\"\n"
        )
    except requests.exceptions.RequestException as erro:
        raise SystemExit(f"\nNão foi possível baixar a base ({erro}).\nVerifique a internet ou use a opção --arquivo (veja o topo deste script).")
    return resposta.content


def extrair(conteudo: bytes) -> None:
    PASTA_REAL.mkdir(parents=True, exist_ok=True)
    encontrados = 0
    with zipfile.ZipFile(io.BytesIO(conteudo)) as zf:
        for nome in zf.namelist():
            base = Path(nome).name
            if base in ARQUIVOS:
                with zf.open(nome) as origem, open(PASTA_REAL / base, "wb") as destino:
                    shutil.copyfileobj(origem, destino)
                encontrados += 1
                print(f"  salvo: {PASTA_REAL / base}")
    if encontrados < 3:
        raise SystemExit("O arquivo não parece ser a base MovieLens (faltam ratings.csv, movies.csv ou links.csv).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Baixa a base MovieLens latest-small.")
    parser.add_argument("--arquivo", help="caminho de um ml-latest-small.zip já baixado pelo navegador")
    args = parser.parse_args()

    if args.arquivo:
        caminho = Path(args.arquivo.strip('"'))
        if not caminho.exists():
            raise SystemExit(f"Arquivo não encontrado: {caminho}")
        conteudo = caminho.read_bytes()
    else:
        conteudo = baixar()
    extrair(conteudo)
    print("Pronto. Agora rode: python scripts/coletar_tmdb.py")


if __name__ == "__main__":
    main()
