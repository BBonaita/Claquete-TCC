"""Histórico de filmes e Meus grupos (abertos pelo menu)."""

from __future__ import annotations

import streamlit as st

from .base import ir, recursos, repositorio, salvar_usuario, usuario
from .componentes import avatar, cabecalho, chips, esc, md, miniatura, nota_br, rotulo_filme, titulo


# ----------------------------------------------------------------- histórico de filmes
def tela_historico() -> None:
    base, *_ = recursos()
    u = usuario()
    cabecalho("historico")
    titulo("Histórico<br>de filmes", "Os filmes que vocês decidiram assistir, do mais recente para o mais antigo.")

    itens = [h for h in u.historico if h["movie_id"] in base.filmes.index]
    if not itens:
        st.info("Ainda não há filmes aqui. Na tela de resultado, toque em “Vamos assistir este!” para guardar a escolha do grupo.")
        if st.button("Começar uma sessão", type="primary", use_container_width=True, key="hist_comecar"):
            ir("grupo", empilhar=False)
        return

    for n, h in enumerate(itens):
        m = h["movie_id"]
        assistido = bool(h.get("assistido")) or m in u.assistidos
        pessoas = h.get("pessoas", [])
        with st.container(key=f"cartao_hist_{n}"):
            c1, c2 = st.columns([1.1, 4], vertical_alignment="center")
            with c1:
                md(miniatura(base, m, largura=56))
            with c2:
                media = f" · média prevista {nota_br(h['media'])}" if h.get("media") else ""
                md(
                    f'<div style="font-size:15px;font-weight:700">{esc(rotulo_filme(base, m))}</div>'
                    f'<div style="font-size:12px;color:var(--mut);margin:2px 0 6px">{esc(h["data"])}{media}</div>'
                    f'<div>{chips(pessoas)}</div>'
                )
            b1, b2, b3 = st.columns([1.2, 2, 1])
            if b1.button("Ver", key=f"hist_ver_{n}", use_container_width=True):
                ir("detalhes", movie_id=m)
            rotulo = "✓ Assistido" if assistido else "Já assisti"
            avaliando = st.session_state.get(f"hist_avaliando_{n}", False)
            if b2.button(rotulo, key=f"hist_assisti_{n}", use_container_width=True, disabled=assistido or avaliando):
                st.session_state[f"hist_avaliando_{n}"] = True
                st.rerun()
            if b3.button("✕", key=f"hist_remover_{n}", use_container_width=True, help="Tirar do histórico"):
                u.historico = [x for x in u.historico if x is not h]
                salvar_usuario(u)
                st.rerun()

            if avaliando and not assistido:
                _avaliar_depois_de_assistir(u, h, n)


def _avaliar_depois_de_assistir(u, h: dict, n: int) -> None:
    """Depois de assistir, cada pessoa dá a nota. O filme passa a contar para todos que estavam no grupo."""
    m = h["movie_id"]
    pessoas = h.get("pessoas", []) or [u.nome]
    md('<div style="font-size:14px;font-weight:600;margin-top:6px">Quanto cada um gostou?</div>')
    notas = {}
    for j, nome in enumerate(pessoas):
        rotulo = f"{nome} (você)" if j == 0 else nome
        notas[nome] = st.segmented_control(
            rotulo, [1, 2, 3, 4, 5], default=4, format_func=lambda x: f"{x} ★", key=f"hist_nota_{n}_{j}", width="stretch"
        ) or 4
    c1, c2 = st.columns([2, 1])
    if c1.button("Salvar como assistido", key=f"hist_salvar_{n}", type="primary", use_container_width=True):
        for j, nome in enumerate(pessoas):
            nota = float(notas[nome])
            if j == 0:  # a primeira pessoa da sessão é sempre quem está logado
                u.notas[str(m)] = nota
                u.assistidos = sorted(set(u.assistidos) | {m})
            elif nome in h.get("contas", {}):  # amigo com conta: a nota fica na conta dele, não aqui
                for c in st.session_state["convidados"]:
                    if c.get("conta") == h["contas"][nome]:
                        c["avaliacoes"][m] = nota
            else:
                salva = u.pessoa_salva(nome)
                avaliacoes = dict(salva["avaliacoes"]) if salva else {}
                avaliacoes[str(m)] = nota
                u.salvar_pessoa(salva["nome"] if salva else nome, avaliacoes)
                for c in st.session_state["convidados"]:  # quem estiver no grupo agora também é atualizado
                    if c["nome"].strip().lower() == nome.strip().lower():
                        c["avaliacoes"][m] = nota
        h["assistido"] = True
        salvar_usuario(u)
        st.session_state.pop(f"hist_avaliando_{n}", None)
        st.toast(f"Contou como assistido para {', '.join(pessoas)}. Ele não será recomendado de novo para vocês.")
        st.rerun()
    if c2.button("Cancelar", key=f"hist_cancelar_{n}", use_container_width=True):
        st.session_state.pop(f"hist_avaliando_{n}", None)
        st.rerun()


# ----------------------------------------------------------------- meus grupos
def tela_grupos() -> None:
    u = usuario()
    cabecalho("grupos")
    titulo("Meus<br>grupos", "Grupos salvos, com as notas de cada pessoa, para não precisar avaliar tudo de novo.")

    _pessoas_salvas(u)
    md('<h2 style="margin:22px 0 12px">Grupos salvos</h2>')
    if not u.grupos:
        st.info("Nenhum grupo salvo ainda. Na tela do grupo, adicione as pessoas e use “Salvar este grupo em Meus grupos”.")
        if st.button("Montar um grupo", type="primary", use_container_width=True, key="grupos_montar"):
            ir("grupo", empilhar=False)
        return

    for n, g in enumerate(u.grupos):
        with st.container(key=f"cartao_grupo_{n}"):
            pessoas = [f"{u.nome} (você)"] + [m["nome"] for m in g["membros"]]
            md(
                f'<div style="font-family:\'Bebas Neue\',sans-serif;font-size:26px;line-height:1;margin-bottom:8px">{esc(g["nome"])}</div>'
                f'<div>{chips(pessoas)}</div>'
            )
            c1, c2 = st.columns([3, 1])
            if c1.button("Usar este grupo", key=f"grupo_usar_{n}", type="primary", use_container_width=True):
                st.session_state["convidados"] = []
                for m in g["membros"]:
                    amigo = repositorio().carregar(m["conta"]) if m.get("conta") in u.amigos else None
                    if amigo is not None:  # amigo com conta: notas atualizadas da conta dele
                        st.session_state["convidados"].append(
                            {"nome": amigo.nome, "avaliacoes": amigo.avaliacoes(), "generos": list(amigo.generos), "conta": amigo.email})
                    else:
                        st.session_state["convidados"].append(
                            {"nome": m["nome"], "avaliacoes": {int(k): float(v) for k, v in m["avaliacoes"].items()}})
                st.session_state["previsoes"] = {}
                ir("grupo", empilhar=False)
            if c2.button("Excluir", key=f"grupo_excluir_{n}", use_container_width=True):
                u.grupos = [x for i, x in enumerate(u.grupos) if i != n]
                salvar_usuario(u)
                st.rerun()


def _pessoas_salvas(u) -> None:
    """Pessoas que já avaliaram filmes com você: dá para reusar as notas delas em outras sessões."""
    md('<h2 style="margin:16px 0 6px">Pessoas salvas</h2>')
    if not u.pessoas:
        st.caption("Quando alguém do grupo terminar de dar as notas, a pessoa fica salva aqui automaticamente.")
        return
    st.caption("As notas ficam guardadas. Na tela do grupo, é só tocar no nome da pessoa para ela entrar com as notas.")
    for n, p in enumerate(u.pessoas):
        with st.container(key=f"cartao_pessoa_{n}"):
            c1, c2 = st.columns([4, 1.4], vertical_alignment="center")
            total = len(p["avaliacoes"])
            c1.markdown(
                f'<div class="cq-linha-membro">{avatar(p["nome"], n + 1, 36)}<div>'
                f'<div style="font-size:15px;font-weight:600">{esc(p["nome"])}</div>'
                f'<div style="font-size:12px;color:var(--mut)">{total} {"filme avaliado" if total == 1 else "filmes avaliados"}</div>'
                "</div></div>",
                unsafe_allow_html=True,
            )
            if c2.button("Excluir", key=f"pessoa_excluir_{n}", use_container_width=True):
                u.pessoas = [x for i, x in enumerate(u.pessoas) if i != n]
                salvar_usuario(u)
                st.rerun()
