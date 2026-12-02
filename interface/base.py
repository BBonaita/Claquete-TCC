"""Estado da sessão, navegação entre telas e recursos compartilhados."""

from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st

from recomendador.dados import carregar_base_padrao
from recomendador.modelo import ModeloFatoracao
from recomendador.usuarios import RepositorioUsuarios, Usuario

RAIZ = Path(__file__).resolve().parent.parent
LOGO = RAIZ / "assets" / "logo-claquete.png"


@st.cache_resource(show_spinner="Preparando as recomendações…")
def recursos():
    """Base de dados, modelo treinado e listas usadas pelas telas (carregados uma vez)."""
    base = carregar_base_padrao()
    modelo = ModeloFatoracao().treinar(base.avaliacoes)
    contagem = base.avaliacoes.groupby("movieId").size().to_dict()
    populares = sorted((int(m) for m in modelo.itens), key=lambda m: -contagem.get(m, 0))
    return base, modelo, contagem, populares


@st.cache_resource
def indice_busca() -> dict[int, str]:
    """Texto de busca de cada filme: título em português + título original, sem acentos."""
    import unicodedata

    base, *_ = recursos()

    def limpar(texto: str) -> str:
        return "".join(c for c in unicodedata.normalize("NFD", str(texto).lower()) if unicodedata.category(c) != "Mn")

    return {
        int(m): limpar(f"{f.titulo} {f.titulo_original}")
        for m, f in base.filmes[["titulo", "titulo_original"]].iterrows()
    }


def buscar_filmes(texto: str, candidatos: list[int], limite: int) -> list[int]:
    """Filmes cujo título (em português ou original) contém todas as palavras digitadas."""
    from .componentes import normalizar

    palavras = normalizar(texto).split()
    indice = indice_busca()
    achados = []
    for m in candidatos:
        alvo = indice.get(m, "")
        if all(p in alvo for p in palavras):
            achados.append(m)
            if len(achados) >= limite:
                break
    return achados


@st.cache_resource
def repositorio() -> RepositorioUsuarios:
    return RepositorioUsuarios()


@lru_cache(maxsize=1)
def logo_base64() -> str:
    return base64.b64encode(LOGO.read_bytes()).decode()


# ----------------------------------------------------------------- estado
def iniciar_estado() -> None:
    padrao = {
        "tela": "cadastro",
        "pilha": [],
        "params": {},
        "usuario": None,  # Usuario logado
        "tema": "noturno",
        "convidados": [],  # [{"nome": str, "avaliacoes": {movieId: nota}}]
        "assinaturas": [],
        "estrategia": "menor_infelicidade",
        "so_disponiveis": "Só o que dá para assistir",
        "k": 5,
        "tipo_sessao": "Filme",
        "modo_votacao": "Simulada pelo app",
        "previsoes": {},  # movieId -> notas previstas por membro (última recomendação)
    }
    for chave, valor in padrao.items():
        st.session_state.setdefault(chave, valor)


def usuario() -> Usuario | None:
    return st.session_state.get("usuario")


def salvar_usuario(u: Usuario) -> None:
    st.session_state["usuario"] = u
    st.session_state["tema"] = u.tema
    repositorio().salvar(u)


def ir(tela: str, empilhar: bool = True, **params) -> None:
    """Troca de tela. `empilhar=False` não guarda a tela atual no histórico do Voltar."""
    pilha = st.session_state["pilha"]
    if empilhar and st.session_state["tela"] != tela:
        pilha.append((st.session_state["tela"], st.session_state["params"]))
    # evita que o Voltar leve para a mesma tela (ex.: Configurações -> menu -> Configurações)
    while pilha and pilha[-1][0] in (tela, "menu"):
        pilha.pop()
    st.session_state["tela"] = tela
    st.session_state["params"] = params
    st.rerun()


def voltar(padrao: str = "grupo") -> None:
    pilha = st.session_state["pilha"]
    tela, params = pilha.pop() if pilha else (padrao, {})
    st.session_state["tela"] = tela
    st.session_state["params"] = params
    st.rerun()


COOKIE_SESSAO = "claquete_sessao"


def entrar_na_conta(u: Usuario, primeiro_acesso: bool, manter: bool = True, depois: str | None = None) -> None:
    """Abre a sessão. Com `manter`, grava um cookie para reconectar se o site for fechado sem querer."""
    st.session_state["usuario"] = u
    st.session_state["tema"] = u.tema
    st.session_state["pilha"] = []
    st.session_state["token_sessao"] = repositorio().criar_sessao(u.email) if manter else None
    if depois:
        ir(depois, empilhar=False)
    if primeiro_acesso:
        if st.session_state.get("codigo_recuperacao_novo"):
            ir("codigo_recuperacao", empilhar=False, onboarding=True)
        ir("generos", empilhar=False, onboarding=True)
    ir("grupo", empilhar=False)


def restaurar_sessao() -> None:
    """Na primeira execução de cada visita, reconecta quem marcou "manter conectado"."""
    if usuario() is not None or st.session_state.get("restauracao_tentada"):
        return
    st.session_state["restauracao_tentada"] = True
    try:
        token = st.context.cookies.get(COOKIE_SESSAO)
    except Exception:  # testes sem navegador
        token = None
    u = repositorio().usuario_da_sessao(token) if isinstance(token, str) else None
    if u is None:
        return
    st.session_state["usuario"] = u
    st.session_state["tema"] = u.tema
    st.session_state["token_sessao"] = token
    st.session_state["tela"] = "grupo"


def recarregar_usuario() -> Usuario | None:
    """Relê a conta do arquivo (amizades e pedidos podem ter mudado em outro aparelho)."""
    u = usuario()
    if u is None:
        return None
    atual = repositorio().carregar(u.email)
    if atual is None:
        return u
    for campo in ("amigos", "pedidos_recebidos", "pedidos_enviados", "codigo_amigo"):
        setattr(u, campo, getattr(atual, campo))
    return u


def sair_da_conta() -> None:
    tema = st.session_state.get("tema", "noturno")
    repositorio().encerrar_sessao(st.session_state.get("token_sessao"))
    for chave in list(st.session_state.keys()):
        del st.session_state[chave]
    iniciar_estado()
    st.session_state["tema"] = tema
    st.session_state["restauracao_tentada"] = True  # o cookie antigo continua no pedido desta visita
    st.rerun()
