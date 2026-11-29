"""Peças visuais reaproveitadas pelas telas."""

from __future__ import annotations

import html
import inspect
import unicodedata

import streamlit as st

from recomendador.dados import Base, generos_em_portugues

from .base import ir, logo_base64, voltar
from .estilo import CORES_CLASSIFICACAO, TEMAS

URL_POSTER = "https://image.tmdb.org/t/p/w342{}"


def tema() -> dict:
    return TEMAS[st.session_state.get("tema", "noturno")]


def md(conteudo: str) -> None:
    st.markdown(conteudo, unsafe_allow_html=True)


def normalizar(texto: str) -> str:
    """Minúsculas e sem acentos, para a busca achar "Coração" digitando "coracao"."""
    return "".join(c for c in unicodedata.normalize("NFD", str(texto).lower()) if unicodedata.category(c) != "Mn")


def esc(texto) -> str:
    return html.escape(str(texto))


# ----------------------------------------------------------------- cabeçalho
def marca(tamanho_logo: int = 38) -> str:
    return (
        f'<div class="cq-marca"><img src="data:image/png;base64,{logo_base64()}" alt="" '
        f'style="width:{tamanho_logo}px;height:{tamanho_logo}px"><span>Claquete</span></div>'
    )


def cabecalho(chave: str, com_voltar: bool = True) -> None:
    """Logo e nome à esquerda, três tracinhos (menu) à direita e, abaixo, o botão Voltar."""
    esq, dir_ = st.columns([5, 1], vertical_alignment="center")
    with esq:
        md(marca())
    with dir_:
        if st.button("☰", key=f"menu_{chave}", help="Abrir menu"):
            ir("menu")
    if com_voltar:
        botao_voltar(chave)


def botao_voltar(chave: str) -> None:
    col, _ = st.columns([2, 3])
    with col:
        if st.button("← Voltar", key=f"voltar_{chave}", use_container_width=True):
            voltar()


def titulo(texto: str, sub: str | None = None, sobrancelha: str | None = None) -> None:
    partes = []
    if sobrancelha:
        partes.append(f'<p class="cq-sobrancelha">{esc(sobrancelha)}</p>')
    partes.append(f'<h1 style="margin:4px 0 6px">{texto}</h1>')
    if sub:
        partes.append(f'<p class="cq-sub">{esc(sub)}</p>')
    md("".join(partes))


# ----------------------------------------------------------------- filmes
def cor_poster(movie_id: int) -> str:
    cores = tema()["posters"]
    return cores[int(movie_id) % len(cores)]


def poster(base: Base, movie_id: int, altura: int = 150, tamanho_titulo: int = 24, rotulo: str = "Pôster") -> str:
    filme = base.filmes.loc[movie_id]
    imagem = ""
    if isinstance(filme["poster"], str) and filme["poster"]:
        imagem = f'<img src="{URL_POSTER.format(filme["poster"])}" alt="Pôster de {esc(filme["titulo"])}">'
    return (
        f'<div class="cq-poster" style="height:{altura}px;background:{cor_poster(movie_id)}">'
        f'<span class="rot">{esc(rotulo)}</span>'
        f'<span class="tit" style="font-size:{tamanho_titulo}px">{esc(filme["titulo"])}</span>{imagem}</div>'
    )


def miniatura(base: Base, movie_id: int, largura: int = 44) -> str:
    """Pôster pequeno, em proporção de pôster (2:3) e centralizado na coluna."""
    filme = base.filmes.loc[movie_id]
    imagem = ""
    if isinstance(filme["poster"], str) and filme["poster"]:
        imagem = (f'<img src="{URL_POSTER.format(filme["poster"])}" alt="" '
                  'style="width:100%;height:100%;object-fit:cover;display:block">')
    return (
        f'<div style="width:{largura}px;height:{int(largura * 1.5)}px;margin:0 auto;border-radius:8px;overflow:hidden;'
        f'background:{cor_poster(movie_id)}">{imagem}</div>'
    )


def campo_busca(rotulo: str, chave: str, dica: str) -> str:
    """Campo de busca com lupa, que pesquisa enquanto a pessoa digita (ou ao apertar Enter)."""
    extras = {}
    parametros = inspect.signature(st.text_input).parameters
    if "icon" in parametros:
        extras["icon"] = ":material/search:"
    if "live" in parametros:
        extras["live"] = True
    texto = st.text_input(rotulo, key=chave, placeholder=dica, **extras)
    if "live" not in parametros:
        st.caption("Digite o nome e aperte Enter para buscar.")
    return texto


def rotulo_filme(base: Base, movie_id: int) -> str:
    f = base.filmes.loc[movie_id]
    ano = f["ano"]
    return f"{f['titulo']} ({int(ano)})" if ano == ano and ano else str(f["titulo"])


def generos_do_filme(base: Base, movie_id: int) -> list[str]:
    detalhes = base.detalhes_do_filme(movie_id)
    return detalhes.get("generos") or generos_em_portugues(base.filmes.loc[movie_id, "generos"])


def classificacao(valor: str | None) -> str:
    if not valor:
        return ""
    cor = CORES_CLASSIFICACAO.get(str(valor).upper(), "#555555")
    texto = "Livre para todos os públicos" if str(valor).upper() == "L" else f"Não recomendado para menores de {valor} anos"
    return f'<span class="cq-classif" style="background:{cor}" title="{texto}" aria-label="{texto}">{esc(valor)}</span>'


def chips(itens: list[str], destaque: set[str] | None = None) -> str:
    destaque = destaque or set()
    return "".join(f'<span class="cq-chip{" acc" if i in destaque else ""}">{esc(i)}</span>' for i in itens)


# ----------------------------------------------------------------- pessoas
def avatar(nome: str, indice: int, tamanho: int = 40) -> str:
    cor = tema()["avatares"][indice % len(tema()["avatares"])]
    inicial = esc((nome or "?")[0].upper())
    return (
        f'<div class="cq-avatar" style="width:{tamanho}px;height:{tamanho}px;background:{cor};'
        f'font-size:{int(tamanho * 0.4)}px">{inicial}</div>'
    )


def barras_notas(nomes: list[str], notas: list[float]) -> str:
    cores = tema()["avatares"]
    linhas = []
    for i, (nome, nota) in enumerate(zip(nomes, notas)):
        linhas.append(
            f'<div class="cq-barra"><span class="nome">{esc(nome)}</span>'
            f'<div class="trilho"><div style="width:{nota / 5 * 100:.0f}%;height:8px;border-radius:4px;background:{cores[i % len(cores)]}"></div></div>'
            f'<span class="valor">{nota_br(nota)}</span></div>'
        )
    return "".join(linhas)


def nota_br(valor: float) -> str:
    return f"{valor:.1f}".replace(".", ",")


def creditos(base: Base) -> None:
    coleta = f" Disponibilidade consultada em {base.coletado_em}." if base.coletado_em and not base.exemplo else ""
    md(
        '<p class="cq-creditos">Este produto usa a API do TMDB, mas não é endossado nem certificado pelo TMDB. '
        "Dados de onde assistir fornecidos pelo JustWatch. Avaliações: MovieLens (GroupLens Research)."
        f"{coleta}</p>"
    )


def aviso_base_exemplo(base: Base) -> None:
    if base.exemplo:
        st.caption("Base de exemplo: filmes, notas e streamings inventados. Veja o README para usar os dados reais.")
        return
    com_dados = len(base.detalhes)
    total = len(base.filmes)
    if com_dados < 0.9 * total:
        st.caption(
            f"Só {com_dados:,} de {total:,} filmes têm nome em português, pôster e trailer. ".replace(",", ".")
            + "Rode `python scripts/coletar_tmdb.py` até o fim e abra o app de novo para completar."
        )
