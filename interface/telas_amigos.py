"""Amigos no Claquete: achar outras contas, mandar e responder pedidos de amizade.

Quem é amigo pode entrar no grupo com as notas da própria conta, sem precisar avaliar
filmes de novo. A outra pessoa só vê as recomendações, não as notas que o amigo deu.
"""

from __future__ import annotations

import streamlit as st

from recomendador.usuarios import ErroCadastro, mascarar_email

from .base import recarregar_usuario, repositorio
from .componentes import avatar, cabecalho, esc, md, titulo


def _linha(nome: str, detalhe: str, indice: int) -> str:
    return (
        f'<div class="cq-linha-membro">{avatar(nome, indice, 36)}<div>'
        f'<div style="font-size:15px;font-weight:600">{esc(nome)}</div>'
        f'<div style="font-size:12px;color:var(--mut)">{esc(detalhe)}</div></div></div>'
    )


def tela_amigos() -> None:
    u = recarregar_usuario()
    repo = repositorio()
    cabecalho("amigos")
    titulo("Amigos no<br>Claquete", "Conecte-se com quem já tem conta. No grupo, a pessoa entra com as notas dela, sem avaliar nada de novo.")

    with st.container(key="cartao_meu_codigo"):
        md('<div style="font-size:13px;color:var(--mut)">Seu código de amigo</div>')
        st.code(u.codigo_amigo, language=None)
        st.caption("Passe o código para seus amigos. Eles também podem te achar pelo seu e-mail.")

    # ------------------------------------------------------------- achar alguém
    md('<h2 style="margin:18px 0 6px">Adicionar amigo</h2>')
    with st.form("form_achar_amigo", border=False):
        c1, c2 = st.columns([3, 1.4], vertical_alignment="bottom")
        termo = c1.text_input("E-mail ou código de amigo", placeholder="amigo@email.com ou CLQ-ABC123")
        if c2.form_submit_button("Procurar", use_container_width=True):
            achado = repo.buscar(termo, u.email)
            st.session_state["amigo_achado"] = achado.email if achado else None
            st.session_state["amigo_buscou"] = termo.strip()
    if st.session_state.get("amigo_buscou"):
        email = st.session_state.get("amigo_achado")
        outro = repo.carregar(email) if email else None
        if outro is None:
            st.info("Nenhuma conta encontrada. Confira o e-mail ou o código. Se a pessoa ainda não usa o Claquete, "
                    "adicione pelo nome na tela do grupo.")
        else:
            with st.container(key="cartao_amigo_achado"):
                c1, c2 = st.columns([3, 2], vertical_alignment="center")
                c1.markdown(_linha(outro.nome, mascarar_email(outro.email), 1), unsafe_allow_html=True)
                if outro.email in u.amigos:
                    c2.button("✓ Amigos", key="achado_ja", disabled=True, use_container_width=True)
                elif outro.email in u.pedidos_enviados:
                    c2.button("Pedido enviado", key="achado_enviado", disabled=True, use_container_width=True)
                else:
                    rotulo = "Aceitar pedido" if outro.email in u.pedidos_recebidos else "Adicionar"
                    if c2.button(rotulo, key="achado_pedir", type="primary", use_container_width=True):
                        try:
                            resultado = repo.pedir_amizade(u.email, outro.email)
                        except ErroCadastro as erro:
                            st.error(str(erro))
                        else:
                            st.toast(f"Agora você e {outro.nome} são amigos." if resultado == "amigos"
                                     else f"Pedido enviado para {outro.nome}.")
                            st.rerun()

    # ------------------------------------------------------------- pedidos recebidos
    if u.pedidos_recebidos:
        md(f'<h2 style="margin:18px 0 6px">Pedidos recebidos ({len(u.pedidos_recebidos)})</h2>')
        st.caption("Ao aceitar, a pessoa pode colocar você nos grupos dela. Ela vê as recomendações, mas não as suas notas.")
        for n, email in enumerate(u.pedidos_recebidos):
            outro = repo.carregar(email)
            if outro is None:
                continue
            with st.container(key=f"cartao_pedido_{n}"):
                md(_linha(outro.nome, mascarar_email(outro.email), n + 2))
                c1, c2 = st.columns(2)
                if c1.button("Aceitar", key=f"pedido_aceitar_{n}", type="primary", use_container_width=True):
                    repo.responder_pedido(u.email, email, aceitar=True)
                    st.toast(f"Agora você e {outro.nome} são amigos.")
                    st.rerun()
                if c2.button("Recusar", key=f"pedido_recusar_{n}", use_container_width=True):
                    repo.responder_pedido(u.email, email, aceitar=False)
                    st.rerun()

    # ------------------------------------------------------------- amigos
    md(f'<h2 style="margin:18px 0 6px">Seus amigos ({len(u.amigos)})</h2>')
    if not u.amigos:
        st.caption("Ainda não há amigos aqui. Procure pelo e-mail ou peça o código de amigo da pessoa.")
    for n, email in enumerate(u.amigos):
        outro = repo.carregar(email)
        if outro is None:
            continue
        total = len(outro.avaliacoes())
        with st.container(key=f"cartao_amigo_{n}"):
            c1, c2 = st.columns([3, 1.6], vertical_alignment="center")
            c1.markdown(_linha(outro.nome, f"{total} {'filme avaliado' if total == 1 else 'filmes avaliados'}", n + 1),
                        unsafe_allow_html=True)
            if c2.button("Remover", key=f"amigo_remover_{n}", use_container_width=True):
                repo.desfazer_amizade(u.email, email)
                st.rerun()

    # ------------------------------------------------------------- pedidos enviados
    if u.pedidos_enviados:
        md('<h2 style="margin:18px 0 6px">Aguardando resposta</h2>')
        for n, email in enumerate(u.pedidos_enviados):
            outro = repo.carregar(email)
            if outro is None:
                continue
            with st.container(key=f"cartao_enviado_{n}"):
                c1, c2 = st.columns([3, 1.6], vertical_alignment="center")
                c1.markdown(_linha(outro.nome, mascarar_email(outro.email), n + 3), unsafe_allow_html=True)
                if c2.button("Cancelar", key=f"enviado_cancelar_{n}", use_container_width=True):
                    repo.cancelar_pedido(u.email, email)
                    st.rerun()
