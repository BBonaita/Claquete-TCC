"""Telas de conta: cadastro/login, gêneros favoritos e filmes assistidos."""

from __future__ import annotations

import time

import streamlit as st

from recomendador.preferencias import GENEROS_APP, mascara_generos
from recomendador.usuarios import (
    OPCOES_AUDIO, OPCOES_IDIOMA, OPCOES_LOCAL, OPCOES_PAIS, OPCOES_TIPO, ErroCadastro, Usuario,
)

from recomendador.usuarios import MINUTOS_CODIGO_EMAIL

from .base import buscar_filmes, entrar_na_conta, ir, logo_base64, recursos, repositorio, salvar_usuario, usuario, voltar
from .email_envio import email_configurado, enviar_codigo
from .componentes import URL_POSTER, aviso_base_exemplo, cabecalho, campo_busca, cor_poster, esc, marca, md, normalizar, rotulo_filme, tema, titulo

CONTA_DEMO = {"nome": "Ana", "email": "demo@claquete.app", "senha": "claquete123", "cidade": "Belo Horizonte"}


# ----------------------------------------------------------------- cadastro e login
def tela_cadastro() -> None:
    md(
        f'<div style="display:flex;flex-direction:column;align-items:center;gap:2px;margin-bottom:8px">'
        f'<img src="data:image/png;base64,{logo_base64()}" alt="Logo do Claquete" style="width:132px;height:132px;object-fit:contain">'
        '<span style="font-family:\'Bebas Neue\',sans-serif;font-size:42px;letter-spacing:2px;line-height:1">Claquete</span>'
        '<span class="cq-sub">O filme certo para o seu grupo</span></div>'
    )
    if st.button("Entrar com a conta de demonstração", icon=":material/play_circle:", use_container_width=True, key="demo"):
        _entrar_demo()
    st.caption("Para conhecer o app sem criar conta. Ou crie a sua conta ou entre abaixo.")
    aba = st.segmented_control(
        "Acesso", ["Criar conta", "Entrar"], default="Criar conta", key="aba_acesso", label_visibility="collapsed", width="stretch"
    )
    if aba == "Entrar":
        _formulario_entrar()
    else:
        _formulario_cadastro()

    st.divider()
    st.caption("A cidade serve para mostrar cinemas perto de você. Use só dados de teste: o app guarda as contas no servidor dele.")


def _formulario_cadastro() -> None:
    with st.form("form_cadastro"):
        nome = st.text_input("Nome ou apelido", placeholder="Como o grupo te chama")
        email = st.text_input("E-mail", placeholder="voce@email.com")
        senha = st.text_input("Senha", type="password", placeholder="Mínimo de 8 caracteres")
        cidade = st.text_input("Cidade", placeholder="Sua cidade")
        c1, c2 = st.columns(2)
        pais = c1.selectbox("País", OPCOES_PAIS)
        idioma = c2.selectbox("Idioma", OPCOES_IDIOMA)
        st.markdown("### Suas preferências")
        tipo = st.segmented_control("O que você mais assiste?", OPCOES_TIPO, default="Ambos", width="stretch")
        audio = st.segmented_control("Filmes e séries: como prefere o áudio?", OPCOES_AUDIO, default="Legendado", width="stretch")
        local = st.segmented_control("Onde prefere assistir?", OPCOES_LOCAL, default="Ambos", width="stretch")
        aceite = st.checkbox("Li e aceito os Termos de uso e a Política de privacidade.")
        enviar = st.form_submit_button("Criar conta", type="primary", use_container_width=True)
    if enviar:
        if not aceite:
            st.error("Para criar a conta, aceite os Termos de uso e a Política de privacidade.")
            return
        try:
            u = repositorio().cadastrar(
                nome, email, senha, cidade=cidade.strip(), pais=pais, idioma=idioma,
                tipo=tipo or "Ambos", audio=audio or "Legendado", local=local or "Ambos",
                tema=st.session_state.get("tema", "noturno"),
            )
        except ErroCadastro as erro:
            st.error(str(erro))
            return
        st.session_state["codigo_recuperacao_novo"] = repositorio().gerar_codigo_recuperacao(u.email)
        entrar_na_conta(u, primeiro_acesso=True)


def _formulario_entrar() -> None:
    with st.form("form_entrar"):
        email = st.text_input("E-mail", placeholder="voce@email.com")
        senha = st.text_input("Senha", type="password", placeholder="Sua senha")
        manter = st.checkbox("Manter conectado neste aparelho", value=True)
        enviar = st.form_submit_button("Entrar", type="primary", use_container_width=True)
    if st.button("Esqueci minha senha", type="tertiary", key="esqueci"):
        ir("recuperar")
    if enviar:
        try:
            u = repositorio().entrar(email, senha)
        except ErroCadastro as erro:
            st.error(str(erro))
            return
        entrar_na_conta(u, primeiro_acesso=not u.generos and not u.assistidos, manter=manter)


AMIGOS_DEMO = [  # contas fictícias para mostrar os amigos na conta de demonstração
    {"nome": "Lucas", "email": "lucas@demo.claquete.app", "generos": ["Ação", "Ficção científica"], "fatia": (6, 18)},
    {"nome": "Bia", "email": "bia@demo.claquete.app", "generos": ["Comédia", "Romance"], "fatia": (12, 26)},
]


def _entrar_demo() -> None:
    repo = repositorio()
    _, _, _, populares = recursos()
    try:
        u = repo.entrar(CONTA_DEMO["email"], CONTA_DEMO["senha"])
    except ErroCadastro:
        u = repo.cadastrar(CONTA_DEMO["nome"], CONTA_DEMO["email"], CONTA_DEMO["senha"], cidade=CONTA_DEMO["cidade"])
        u.generos = ["Drama", "Suspense", "Ficção científica", "Comédia"]
        u.assistidos = populares[:6]
        repo.salvar(u)
    for amigo in AMIGOS_DEMO:
        if repo.carregar(amigo["email"]) is None:
            import secrets
            a = repo.cadastrar(amigo["nome"], amigo["email"], secrets.token_urlsafe(16))
            a.generos = amigo["generos"]
            inicio, fim = amigo["fatia"]
            a.notas = {str(m): float(4 + (k % 3) / 2) for k, m in enumerate(populares[inicio:fim])}
            repo.salvar(a)
        if amigo["email"] not in repo.carregar(CONTA_DEMO["email"]).amigos:
            repo.pedir_amizade(amigo["email"], CONTA_DEMO["email"])
            repo.responder_pedido(CONTA_DEMO["email"], amigo["email"], aceitar=True)
    entrar_na_conta(repo.carregar(CONTA_DEMO["email"]), primeiro_acesso=False)


# ----------------------------------------------------------------- esqueci minha senha
def tela_recuperar() -> None:
    md(marca())
    col, _ = st.columns([2, 3])
    with col:
        if st.button("← Voltar", key="voltar_recuperar", use_container_width=True):
            voltar("cadastro")
    titulo("Esqueci<br>minha senha", "Crie uma senha nova com um código. Você continua com as mesmas notas, grupos e histórico.")
    repo = repositorio()
    email = st.text_input("E-mail da conta", placeholder="voce@email.com", key="rec_email")

    if email_configurado():
        if st.button("Enviar código por e-mail", key="rec_enviar", use_container_width=True):
            ultimo = st.session_state.get("rec_ultimo_envio", 0)
            if not email.strip():
                st.error("Digite o e-mail da conta.")
            elif time.time() - ultimo < 60:
                st.warning("Espere um minuto antes de pedir outro código.")
            else:
                st.session_state["rec_ultimo_envio"] = time.time()
                codigo = repo.pedir_codigo_email(email)
                if codigo:
                    conta = repo.carregar(email)
                    try:
                        enviar_codigo(email.strip(), conta.nome, codigo, MINUTOS_CODIGO_EMAIL)
                    except Exception:
                        st.error("Não conseguimos enviar o e-mail agora. Tente de novo mais tarde ou use o seu código de recuperação.")
                        return
                # mesma mensagem com ou sem conta, para não revelar quem está cadastrado
                st.success(f"Se existir uma conta com esse e-mail, enviamos um código de 6 números. Ele vale por {MINUTOS_CODIGO_EMAIL} minutos.")
        st.caption("Não recebeu? Olhe a caixa de spam. Você também pode usar o código de recuperação que apareceu quando criou a conta.")
    else:
        st.caption("Digite o código de recuperação que apareceu quando você criou a conta (ex.: ABCD-EFGH-JKLM).")

    with st.form("form_recuperar"):
        rotulo = "Código do e-mail ou código de recuperação" if email_configurado() else "Código de recuperação"
        codigo = st.text_input(rotulo, placeholder="123456 ou ABCD-EFGH-JKLM" if email_configurado() else "ABCD-EFGH-JKLM")
        nova = st.text_input("Senha nova", type="password", placeholder="Mínimo de 8 caracteres")
        repetir = st.text_input("Repita a senha nova", type="password")
        enviar = st.form_submit_button("Criar senha nova", type="primary", use_container_width=True)
    if enviar:
        if nova != repetir:
            st.error("As duas senhas não são iguais.")
            return
        try:
            novo_codigo = repo.redefinir_senha(email, codigo, nova)
        except ErroCadastro as erro:
            st.error(str(erro))
            return
        st.session_state["codigo_recuperacao_novo"] = novo_codigo
        st.session_state["senha_redefinida"] = True
        entrar_na_conta(repo.carregar(email), primeiro_acesso=False, depois="codigo_recuperacao")


def tela_codigo_recuperacao() -> None:
    """Mostra uma única vez o código que permite criar uma senha nova sem e-mail."""
    codigo = st.session_state.get("codigo_recuperacao_novo")
    onboarding = st.session_state["params"].get("onboarding", False)
    if not codigo:
        ir("grupo", empilhar=False)
    md(marca())
    if st.session_state.pop("senha_redefinida", False):
        st.success("Pronto! Sua senha foi trocada e os outros aparelhos foram desconectados.")
    titulo("Guarde seu<br>código de recuperação",
           "Com ele você cria uma senha nova se esquecer a atual, mesmo sem acesso ao e-mail.")
    with st.container(key="cartao_codigo_recuperacao"):
        st.code(codigo, language=None)
    st.caption("Ele aparece só agora: toque no ícone de copiar, anote em um lugar seguro ou tire um print. "
               "Se perder, gere outro em Configurações.")
    if st.button("Já guardei o código", type="primary", use_container_width=True, key="codigo_guardado"):
        st.session_state.pop("codigo_recuperacao_novo", None)
        if onboarding:
            ir("generos", empilhar=False, onboarding=True)
        ir("grupo", empilhar=False)


# ----------------------------------------------------------------- etapas do primeiro acesso
def _linha_etapa(chave: str, etapa: int, pular_para: str) -> None:
    c1, c2, c3 = st.columns([2, 2, 1.4], vertical_alignment="center")
    with c1:
        if st.button("← Voltar", key=f"voltar_{chave}", use_container_width=True):
            voltar("cadastro")
    with c2:
        md(f'<div class="cq-etapa"><i class="on"></i><i class="{"on" if etapa == 2 else ""}"></i>{etapa} de 2</div>')
    with c3:
        if st.button("Pular", key=f"pular_{chave}", type="tertiary"):
            if pular_para == "assistidos":
                ir("assistidos", onboarding=True)
            ir("grupo", empilhar=False)


def tela_generos() -> None:
    u = usuario()
    onboarding = st.session_state["params"].get("onboarding", False)
    cabecalho("generos", com_voltar=not onboarding)
    if onboarding:
        _linha_etapa("generos", 1, "assistidos")
    titulo("Quais gêneros<br>você curte?", "Escolha 3 ou mais. Vale para filmes e séries.")

    escolhidos = st.session_state.setdefault("generos_rascunho", [g for g in u.generos if g in GENEROS_APP])
    cores = tema()["generos"]
    # cor de fundo de cada círculo (a seleção é mostrada pela borda e pelo ✓)
    md("<style>" + "".join(
        f'[class*="st-key-genero_{i}_"] button {{ background: {cores[i % len(cores)]} !important; }}' for i in range(len(GENEROS_APP))
    ) + "</style>")
    colunas = st.columns(3)
    for i, g in enumerate(GENEROS_APP):
        marcado = g in escolhidos
        with colunas[i % 3]:
            with st.container(key=f"genero_{i}_{'on' if marcado else 'off'}"):
                if st.button(g, key=f"btn_genero_{i}", use_container_width=True):
                    st.session_state["generos_rascunho"] = [x for x in escolhidos if x != g] if marcado else escolhidos + [g]
                    st.rerun()
    if "Dorama" in escolhidos:
        st.caption("Doramas são séries: por enquanto o app recomenda só filmes, mas guardamos sua preferência.")
    rotulo = f"Continuar · {len(escolhidos)} escolhidos" if onboarding else "Salvar gêneros"
    if st.button(rotulo, type="primary", use_container_width=True, key="salvar_generos"):
        u.generos = [g for g in GENEROS_APP if g in escolhidos]
        salvar_usuario(u)
        st.session_state.pop("generos_rascunho", None)
        if onboarding:
            ir("assistidos", onboarding=True)
        voltar("configuracoes")


def tela_assistidos() -> None:
    base, modelo, contagem, populares = recursos()
    u = usuario()
    onboarding = st.session_state["params"].get("onboarding", False)
    cabecalho("assistidos", com_voltar=not onboarding)
    if onboarding:
        _linha_etapa("assistidos", 2, "grupo")
    titulo("Quais você<br>já assistiu?", "Toque nos filmes que você viu e gostou.")
    aviso_base_exemplo(base)

    selecionados = set(st.session_state.setdefault("assistidos_rascunho", list(u.assistidos)))
    busca = campo_busca("Buscar filme", "busca_assistidos", "Nome em português ou no original")
    limite = st.session_state.setdefault("limite_assistidos", 12)

    if busca.strip():
        lista = buscar_filmes(busca, populares, limite)
    else:
        # primeiro os populares dos gêneros escolhidos, depois os demais
        mascara = mascara_generos(modelo, base, u.generos)
        do_genero = {int(m) for m, ok in zip(modelo.itens, mascara) if ok}
        lista = sorted(populares[:300], key=lambda m: (m not in do_genero, -contagem.get(m, 0)))[:limite]
        # os já marcados aparecem primeiro, para a pessoa ver o que escolheu
        lista = sorted(selecionados, key=lambda m: -contagem.get(m, 0)) + [m for m in lista if m not in selecionados]

    if not lista:
        st.info("Nenhum filme encontrado com esse nome.")
    # cada pôster é o próprio botão: tocar marca ou desmarca o filme
    regras = []
    for m in lista:
        filme = base.filmes.loc[m]
        fundo = cor_poster(m)
        if isinstance(filme["poster"], str) and filme["poster"]:
            fundo = f'linear-gradient(rgba(0,0,0,0) 45%, rgba(0,0,0,.8)), url("{URL_POSTER.format(filme["poster"])}") center / cover, {fundo}'
        regras.append(f'[class*="st-key-filme_{m}_"] button {{ background: {fundo} !important; }}')
    md("<style>" + "".join(regras) + "</style>")
    colunas = st.columns(3)
    for i, m in enumerate(lista):
        marcado = m in selecionados
        with colunas[i % 3]:
            with st.container(key=f"filme_{m}_{'on' if marcado else 'off'}"):
                if st.button(str(base.filmes.loc[m, "titulo"]), key=f"assisti_{m}", use_container_width=True):
                    selecionados.symmetric_difference_update({m})
                    st.session_state["assistidos_rascunho"] = sorted(selecionados)
                    st.rerun()
    if not busca.strip() and st.button("Mostrar mais filmes", use_container_width=True, key="mais_assistidos"):
        st.session_state["limite_assistidos"] = limite + 12
        st.rerun()

    rotulo = f"Concluir · {len(selecionados)} assistidos" if onboarding else "Salvar"
    if st.button(rotulo, type="primary", use_container_width=True, key="salvar_assistidos"):
        u.assistidos = sorted(selecionados)
        salvar_usuario(u)
        st.session_state.pop("assistidos_rascunho", None)
        if onboarding:
            ir("grupo", empilhar=False)
        voltar("configuracoes")
