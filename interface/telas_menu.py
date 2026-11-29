"""Menu lateral (três tracinhos) e Configurações."""

from __future__ import annotations

import time

import streamlit as st

from recomendador.usuarios import OPCOES_AUDIO, OPCOES_IDIOMA, OPCOES_LOCAL, OPCOES_PAIS, OPCOES_TIPO

from .base import ir, recursos, sair_da_conta, salvar_usuario, usuario, voltar
from .componentes import avatar, cabecalho, chips, esc, marca, md, poster

TEMAS_ROTULO = {"noturno": "Noturno", "dia": "Dia"}


def _escolher_tema(chave: str) -> None:
    u = usuario()
    novo = st.segmented_control(
        "Tema do aplicativo", list(TEMAS_ROTULO), format_func=TEMAS_ROTULO.get, default=st.session_state["tema"],
        key=chave, width="stretch",
    )
    if novo and novo != st.session_state["tema"]:
        st.session_state["tema"] = novo
        if u:
            u.tema = novo
            salvar_usuario(u)
        st.rerun()


# ----------------------------------------------------------------- menu lateral
def tela_menu() -> None:
    u = usuario()
    c1, c2 = st.columns([5, 1], vertical_alignment="center")
    c1.markdown(marca(), unsafe_allow_html=True)
    with c2:
        if st.button("✕", key="fechar_menu", help="Fechar menu"):
            voltar()

    md(
        f'<div class="cq-cartao" style="display:flex;align-items:center;gap:12px;margin-bottom:8px">{avatar(u.nome, 0, 44)}'
        f'<div><div style="font-size:15px;font-weight:700">{esc(u.nome)}</div>'
        f'<div style="font-size:12px;color:var(--mut)">{esc(u.email)}</div></div></div>'
    )

    itens = [
        ("Início", "inicio", ":material/home:"), ("Nova sessão", "nova", ":material/add_circle:"),
        ("Histórico de filmes", "historico", ":material/history:"), ("Meus grupos", "grupos", ":material/group:"),
        ("Configurações", "config", ":material/settings:"),
    ]
    for rotulo, acao, icone in itens:
        if st.button(rotulo, key=f"nav_{acao}", icon=icone, use_container_width=True,
                     type="primary" if acao == "inicio" else "secondary"):
            if acao == "inicio":
                ir("grupo", empilhar=False)
            elif acao == "nova":
                st.session_state["convidados"] = []
                st.session_state["previsoes"] = {}
                ir("grupo", empilhar=False)
            elif acao == "config":
                ir("configuracoes", empilhar=False)
            elif acao == "historico":
                ir("historico", empilhar=False)
            elif acao == "grupos":
                ir("grupos", empilhar=False)

    st.divider()
    _escolher_tema("tema_menu")
    st.divider()
    if st.button("Sair da conta", key="nav_sair", icon=":material/logout:", use_container_width=True):
        sair_da_conta()


# ----------------------------------------------------------------- configurações
def tela_configuracoes() -> None:
    base, *_ = recursos()
    u = usuario()
    cabecalho("configuracoes")
    md('<h1 style="margin:4px 0 12px;font-size:38px">Configurações</h1>')

    with st.container(key="cartao_perfil"):
        md(
            f'<div style="display:flex;align-items:center;gap:14px">{avatar(u.nome, 0, 48)}'
            f'<div><div style="font-size:16px;font-weight:700">{esc(u.nome)}</div>'
            f'<div style="font-size:13px;color:var(--mut)">{esc(u.email)}</div></div></div>'
        )
        with st.expander("Editar perfil e localização"):
            with st.form("form_perfil", border=False):
                nome = st.text_input("Nome ou apelido", value=u.nome)
                cidade = st.text_input("Cidade", value=u.cidade)
                c1, c2 = st.columns(2)
                pais = c1.selectbox("País", OPCOES_PAIS, index=OPCOES_PAIS.index(u.pais) if u.pais in OPCOES_PAIS else 0)
                idioma = c2.selectbox("Idioma", OPCOES_IDIOMA, index=OPCOES_IDIOMA.index(u.idioma) if u.idioma in OPCOES_IDIOMA else 0)
                if st.form_submit_button("Salvar perfil", type="primary", use_container_width=True):
                    if nome.strip():
                        u.nome, u.cidade, u.pais, u.idioma = nome.strip()[:20], cidade.strip(), pais, idioma
                        salvar_usuario(u)
                        st.toast("Perfil atualizado.")
                        st.rerun()

    st.markdown("## Aparência")
    tema = st.segmented_control(
        "Tema do aplicativo", list(TEMAS_ROTULO), format_func=TEMAS_ROTULO.get, default=u.tema, key="cfg_tema", width="stretch"
    )

    st.markdown("## Seus gostos")
    with st.container(key="cartao_generos"):
        c1, c2 = st.columns([3, 1.3], vertical_alignment="center")
        c1.markdown("**Gêneros favoritos**")
        if c2.button("Editar", key="editar_generos", type="tertiary"):
            ir("generos")
        md(chips(u.generos) if u.generos else '<span style="color:var(--mut);font-size:13px">Nenhum gênero escolhido.</span>')
    with st.container(key="cartao_assistidos"):
        c1, c2 = st.columns([3, 1.3], vertical_alignment="center")
        c1.markdown(f"**Filmes assistidos**  \n{len(u.assistidos)} marcados · {len(u.notas)} com nota")
        if c2.button("Editar", key="editar_assistidos", type="tertiary"):
            ir("assistidos")
        capas = [m for m in u.assistidos if m in base.filmes.index][:5]
        if capas:
            colunas = st.columns(6)
            for col, m in zip(colunas, capas):
                col.markdown(poster(base, m, altura=62, tamanho_titulo=0, rotulo=""), unsafe_allow_html=True)
        if st.button("Ver e editar notas com estrelas", key="ver_notas", use_container_width=True):
            ir("avaliar", indice=0, visita=time.time())

    st.markdown("## Preferências")
    tipo = st.segmented_control("O que mais assiste", OPCOES_TIPO, default=u.tipo, key="cfg_tipo", width="stretch")
    audio = st.segmented_control("Áudio", OPCOES_AUDIO, default=u.audio, key="cfg_audio", width="stretch")
    local = st.segmented_control("Onde prefere assistir", OPCOES_LOCAL, default=u.local, key="cfg_local", width="stretch")

    # nada muda até tocar em "Salvar alterações"
    novos = {"tema": tema or u.tema, "tipo": tipo or u.tipo, "audio": audio or u.audio, "local": local or u.local}
    pendente = any(getattr(u, campo) != valor for campo, valor in novos.items())
    if pendente:
        st.caption("Você tem alterações que ainda não foram salvas.")
    if st.button("Salvar alterações", key="cfg_salvar", type="primary", use_container_width=True, disabled=not pendente):
        for campo, valor in novos.items():
            setattr(u, campo, valor)
        salvar_usuario(u)  # também aplica o tema escolhido
        st.toast("Alterações salvas.")
        st.rerun()

    st.divider()
    if st.button("Sair da conta", key="cfg_sair", use_container_width=True):
        sair_da_conta()
