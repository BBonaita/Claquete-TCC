"""Telas da sessão em grupo: grupo e streamings, avaliar filmes, estratégia e resultado."""

from __future__ import annotations

import random
import time
from datetime import datetime

import numpy as np
import streamlit as st

from recomendador.agregacao import DESCRICOES, ESTRATEGIAS
from recomendador.grupo import recomendar_para_grupo
from recomendador.preferencias import aplicar_bonus_generos

from .base import buscar_filmes, ir, recarregar_usuario, recursos, repositorio, salvar_usuario, usuario, voltar
from .estilo import CORES_STREAMING, css_streamings
from .componentes import (
    avatar, aviso_base_exemplo, barras_notas, cabecalho, campo_busca, chips, creditos, esc, generos_do_filme, md,
    miniatura, normalizar, nota_br, poster, rotulo_filme, titulo,
)

MAX_PESSOAS = 6
OPCOES_FILTRO = ["Só o que dá para assistir", "Todos os filmes"]
OPCOES_K = [3, 5, 8, 10]
OPCOES_VOTACAO = ["Simulada pelo app", "O grupo vota"]


def membros() -> list[dict]:
    """A pessoa logada vem primeiro; depois, os convidados da sessão."""
    u = usuario()
    lista = [{"nome": u.nome, "avaliacoes": u.avaliacoes(), "generos": u.generos, "eh_usuario": True}]
    for c in st.session_state["convidados"]:
        lista.append({"nome": c["nome"], "avaliacoes": c["avaliacoes"], "generos": c.get("generos", []),
                      "eh_usuario": False, "conta": c.get("conta")})
    return lista


def _guardar(chave: str, valor) -> None:
    if valor is not None:
        st.session_state[chave] = valor


# ----------------------------------------------------------------- 1. grupo e streamings
def tela_grupo() -> None:
    base, *_ = recursos()
    cabecalho("grupo", com_voltar=False)
    titulo(
        "Quem vai<br>assistir?",
        "Cada pessoa avalia alguns filmes que já viu. A gente encontra o que agrada todo mundo.",
        sobrancelha="Sessão de hoje",
    )
    aviso_base_exemplo(base)

    for i, m in enumerate(membros()):
        n = len(m["avaliacoes"])
        status = "Ainda não avaliou" if not n else ("1 filme avaliado" if n == 1 else f"{n} filmes avaliados")
        if m.get("conta"):
            status = f"Conta do Claquete · {status.lower()}" if n else "Conta do Claquete · ainda não avaliou filmes na conta"
        with st.container(key=f"cartao_membro_{i}"):
            c1, c2, c3 = st.columns([4, 2, 1] if not m["eh_usuario"] else [5, 2, 0.01], vertical_alignment="center")
            with c1:
                rotulo = f'{esc(m["nome"])}<span style="color:var(--mut);font-weight:500"> (você)</span>' if m["eh_usuario"] else esc(m["nome"])
                md(
                    f'<div class="cq-linha-membro">{avatar(m["nome"], i)}<div>'
                    f'<div style="font-size:15px;font-weight:600">{rotulo}</div>'
                    f'<div style="font-size:12px;color:var(--mut)">{status}</div></div></div>'
                )
            with c2:
                if not m.get("conta"):  # amigos entram com as notas da própria conta
                    if st.button("Editar" if n else "Avaliar", key=f"avaliar_{i}", type="tertiary"):
                        ir("avaliar", indice=i, visita=time.time())
            if not m["eh_usuario"]:
                with c3:
                    if st.button("✕", key=f"remover_{i}", help=f"Tirar {m['nome']} do grupo", type="tertiary"):
                        st.session_state["convidados"].pop(i - 1)
                        st.rerun()

    if len(membros()) < MAX_PESSOAS:
        with st.form("form_pessoa", clear_on_submit=True, border=False):
            c1, c2 = st.columns([3, 2], vertical_alignment="bottom")
            nome = c1.text_input("Adicionar pessoa", placeholder="Nome de quem vai assistir")
            if c2.form_submit_button("+ Adicionar", use_container_width=True) and nome.strip():
                adicionar_convidado(nome.strip()[:20])
                st.rerun()

        u = usuario()
        na_sessao = {c["nome"].strip().lower() for c in st.session_state["convidados"]}
        salvas = [p for p in u.pessoas if p["nome"].strip().lower() not in na_sessao]
        if salvas:
            st.markdown('<p style="font-size:14px;font-weight:600;margin:4px 0 0">Pessoas salvas</p>', unsafe_allow_html=True)
            st.caption("Toque para adicionar ao grupo com as notas que a pessoa já deu.")
            escolhida = st.pills(
                "Pessoas salvas", [p["nome"] for p in salvas], selection_mode="single",
                key=f"w_pessoas_salvas_{len(st.session_state['convidados'])}", label_visibility="collapsed",
            )
            if escolhida:
                adicionar_convidado(escolhida)
                st.rerun()

        _amigos_no_grupo()

    if st.session_state["convidados"]:
        with st.expander("Salvar este grupo em Meus grupos"):
            with st.form("form_salvar_grupo", border=False):
                nome_grupo = st.text_input("Nome do grupo", placeholder="Ex.: Família, Amigos da facul")
                if st.form_submit_button("Salvar grupo", type="primary", use_container_width=True):
                    salvar_grupo(nome_grupo)

    st.markdown("### Streamings que vocês assinam")
    if base.provedores:
        tema_atual = st.session_state["tema"]
        marcados = set(st.session_state["assinaturas"])
        principais = [p for p in base.provedores if p in CORES_STREAMING]
        outros = [p for p in base.provedores if p not in CORES_STREAMING]
        md(css_streamings("w_assinaturas", principais, tema_atual))
        escolhidos = st.pills(
            "Streamings", principais, selection_mode="multi", default=[p for p in principais if p in marcados],
            key="w_assinaturas", label_visibility="collapsed",
        )
        escolhidos_outros = [p for p in outros if p in marcados]
        if outros:
            with st.expander(f"Canais da Amazon e outros serviços ({len(outros)})", expanded=bool(escolhidos_outros)):
                md(css_streamings("w_assinaturas_outros", outros, tema_atual))
                escolhidos_outros = st.pills(
                    "Outros streamings", outros, selection_mode="multi", default=escolhidos_outros,
                    key="w_assinaturas_outros", label_visibility="collapsed",
                )
                st.caption("Os canais da Amazon são assinados à parte, dentro do Prime Video.")
        st.session_state["assinaturas"] = list(escolhidos) + list(escolhidos_outros)
        n = len(st.session_state["assinaturas"])
        st.caption(f"{n} {'selecionado' if n == 1 else 'selecionados'} · basta uma pessoa do grupo assinar.")
    else:
        st.info("Ainda não há dados de streaming. Rode `scripts/coletar_tmdb.py` (veja o README).")

    if st.button("Encontrar o filme →", type="primary", use_container_width=True, key="ir_estrategia"):
        ir("estrategia")


def _amigos_no_grupo() -> None:
    """Amigos com conta no Claquete entram no grupo com as notas deles."""
    u = recarregar_usuario()
    repo = repositorio()
    no_grupo = {c.get("conta") for c in st.session_state["convidados"]}
    amigos = [a for a in (repo.carregar(e) for e in u.amigos if e not in no_grupo) if a is not None]
    if amigos:
        st.markdown('<p style="font-size:14px;font-weight:600;margin:8px 0 0">Amigos no Claquete</p>', unsafe_allow_html=True)
        st.caption("Entram com as notas da conta deles, sem precisar avaliar.")
        por_rotulo = {a.nome if sum(b.nome == a.nome for b in amigos) == 1 else f"{a.nome} ({a.codigo_amigo})": a for a in amigos}
        escolhido = st.pills(
            "Amigos no Claquete", list(por_rotulo), selection_mode="single",
            key=f"w_amigos_{len(st.session_state['convidados'])}", label_visibility="collapsed",
        )
        if escolhido:
            adicionar_amigo(por_rotulo[escolhido].email)
            st.rerun()
    pendentes = len(u.pedidos_recebidos)
    rotulo = f"Encontrar amigos no Claquete ({pendentes} pedido{'s' if pendentes > 1 else ''})" if pendentes else "Encontrar amigos no Claquete"
    if st.button(rotulo, key="grupo_achar_amigos", icon=":material/person_add:", type="tertiary"):
        ir("amigos")


def adicionar_amigo(email: str) -> None:
    """Põe no grupo um amigo com conta: as notas vêm da conta dele, sempre atualizadas."""
    amigo = repositorio().carregar(email)
    if amigo is None or email not in usuario().amigos:
        st.toast("Essa pessoa não está mais na sua lista de amigos.")
        return
    if any(c.get("conta") == email for c in st.session_state["convidados"]):
        return
    st.session_state["convidados"].append(
        {"nome": amigo.nome, "avaliacoes": amigo.avaliacoes(), "generos": list(amigo.generos), "conta": email}
    )
    n = len(amigo.avaliacoes())
    if n:
        st.toast(f"{amigo.nome} entrou com {'a nota' if n == 1 else f'as {n} notas'} da conta.")
    else:
        st.toast(f"{amigo.nome} ainda não avaliou filmes na conta. Até avaliar, o app usa a nota média do público para essa pessoa.")


def adicionar_convidado(nome: str) -> None:
    """Põe a pessoa no grupo; se ela já estiver salva, vêm junto as notas que ela deu."""
    if any(c["nome"].strip().lower() == nome.strip().lower() for c in st.session_state["convidados"]):
        st.toast(f"{nome} já está no grupo.")
        return
    salva = usuario().pessoa_salva(nome)
    avaliacoes = {int(m): float(n) for m, n in salva["avaliacoes"].items()} if salva else {}
    st.session_state["convidados"].append({"nome": salva["nome"] if salva else nome, "avaliacoes": avaliacoes})
    if salva:
        st.toast(f"Carregamos as {len(avaliacoes)} notas salvas de {salva['nome']}.")


def salvar_grupo(nome: str) -> None:
    nome = nome.strip()[:30]
    if not nome:
        st.error("Dê um nome ao grupo.")
        return
    u = usuario()
    membros_salvos = [
        {"nome": c["nome"], "avaliacoes": {} if c.get("conta") else {str(m): float(n) for m, n in c["avaliacoes"].items()},
         **({"conta": c["conta"]} if c.get("conta") else {})}
        for c in st.session_state["convidados"]
    ]
    u.grupos = [g for g in u.grupos if g["nome"].lower() != nome.lower()] + [{"nome": nome, "membros": membros_salvos}]
    salvar_usuario(u)
    st.toast(f"Grupo “{nome}” salvo em Meus grupos.")


def botao_escolher(movie_id: int, chave: str) -> None:
    """Guarda no histórico o filme que o grupo decidiu assistir."""
    u = usuario()
    hoje = datetime.now().strftime("%d/%m/%Y")
    ja_salvo = any(h["movie_id"] == movie_id and h["data"].startswith(hoje) for h in u.historico)
    if ja_salvo:
        st.button("✓ Está no seu histórico", key=f"escolhido_{chave}_{movie_id}", use_container_width=True, disabled=True)
        return
    if st.button("Vamos assistir este!", key=f"escolher_{chave}_{movie_id}", type="primary", use_container_width=True):
        previsao = st.session_state["previsoes"].get(movie_id, [])
        u.historico.insert(0, {
            "movie_id": int(movie_id),
            "data": datetime.now().strftime("%d/%m/%Y %H:%M"),
            "pessoas": [m["nome"] for m in membros()],
            "contas": {m["nome"]: m["conta"] for m in membros() if m.get("conta")},
            "media": round(sum(previsao) / len(previsao), 2) if previsao else None,
            "estrategia": ESTRATEGIAS[st.session_state["estrategia"]],
        })
        salvar_usuario(u)
        st.toast("Filme guardado no seu histórico.")
        st.rerun()


# ----------------------------------------------------------------- 2. avaliar filmes
def tela_avaliar() -> None:
    base, modelo, contagem, populares = recursos()
    i = st.session_state["params"].get("indice", 0)
    lista = membros()
    if i >= len(lista) or lista[i].get("conta"):  # amigos com conta não são editados aqui
        voltar()
    m = lista[i]
    u = usuario()
    cabecalho("avaliar")
    titulo(f"{esc(m['nome'])}, o que você<br>já assistiu?", "Dê estrelas para pelo menos 5 filmes. Quanto mais, melhor a indicação.")
    aviso_base_exemplo(base)

    if m["eh_usuario"]:
        # os filmes marcados no cadastro ("assisti e gostei") entram na lista com nota alta
        atuais = {int(f): 4.5 for f in u.assistidos}
        atuais.update({int(k): float(v) for k, v in u.notas.items()})
    else:
        atuais = {int(k): float(v) for k, v in m["avaliacoes"].items()}
    # rascunho desta visita à tela: só vale depois de tocar em "Pronto"
    visita = st.session_state["params"].get("visita", 0)
    chave = f"av_{i}_{visita}"
    rascunho: dict[int, float] = st.session_state.setdefault(f"{chave}_rascunho", dict(atuais))
    versao = st.session_state.setdefault(f"{chave}_versao", 0)  # muda para os campos "nascerem de novo"

    if not m["eh_usuario"] and st.button("Preencher com um perfil de exemplo", key=f"exemplo_{i}", use_container_width=True):
        st.session_state[f"{chave}_rascunho"] = _perfil_exemplo(base)
        st.session_state[f"{chave}_versao"] = versao + 1
        st.rerun()

    md(f'<h3 style="margin:18px 0 10px">Seus filmes ({len(rascunho)})</h3>')
    if not rascunho:
        st.caption("Ainda não há filmes. Busque ou escolha no catálogo abaixo e toque em “+ Adicionar”.")
    for f in reversed(list(rascunho)):  # os últimos adicionados aparecem primeiro
        if f not in base.filmes.index:
            continue
        with st.container(key=f"cartao_nota_{f}"):
            c1, c2 = st.columns([6, 1], vertical_alignment="center")
            c1.markdown(f'<div style="font-size:14px;font-weight:600">{esc(rotulo_filme(base, f))}</div>', unsafe_allow_html=True)
            if c2.button("✕", key=f"{chave}_tirar_{f}", help="Tirar da lista", type="tertiary"):
                rascunho.pop(f, None)
                st.rerun()
            padrao = int(min(5, max(1, rascunho[f] + 0.5)))  # arredonda 4,5 para 5 estrelas
            estrelas = st.segmented_control(
                f"Nota para {rotulo_filme(base, f)}", [1, 2, 3, 4, 5], default=padrao, format_func=lambda n: f"{n} ★",
                key=f"{chave}_nota_{f}_{versao}", width="stretch", label_visibility="collapsed",
            )
            if estrelas:
                rascunho[f] = float(estrelas)
    if m["eh_usuario"] and u.assistidos:
        st.caption("Os filmes que você marcou como assistidos no cadastro já estão na lista. Ajuste as estrelas se quiser.")

    total = len(rascunho)
    if st.button(f"Pronto · {total} {'avaliado' if total == 1 else 'avaliados'}", type="primary", use_container_width=True, key=f"pronto_{i}"):
        novas = dict(rascunho)
        if m["eh_usuario"]:
            u.notas = {str(f): n for f, n in novas.items()}
            u.assistidos = [f for f in u.assistidos if f in novas]  # quem saiu da lista deixa de ser "assistido"
            salvar_usuario(u)
        else:
            st.session_state["convidados"][i - 1]["avaliacoes"] = novas
            u.salvar_pessoa(m["nome"], novas)  # fica em "Pessoas salvas" para as próximas sessões
            salvar_usuario(u)
        st.session_state.pop(f"{chave}_rascunho", None)
        voltar()

    md('<h3 style="margin:22px 0 10px">Adicionar mais filmes</h3>')
    # busca para adicionar filmes, sempre disponível, mesmo com vários já escolhidos
    busca = campo_busca("Buscar filme para adicionar", f"{chave}_busca_{versao}", "Ex.: Vingadores ou Avengers")
    limite = st.session_state.setdefault(f"{chave}_limite", 8)
    if busca.strip():
        achados = buscar_filmes(busca, [f for f in populares if f not in rascunho], 12)
        if not achados:
            st.caption("Nenhum filme encontrado com esse nome. Tente o nome original, em inglês.")
    else:
        # catálogo: os mais populares, primeiro os dos gêneros favoritos da pessoa
        st.caption("Ou escolha no catálogo abaixo, com os filmes mais populares:")
        do_genero = set()
        if m["generos"]:
            from recomendador.preferencias import mascara_generos
            do_genero = {int(x) for x, ok in zip(modelo.itens, mascara_generos(modelo, base, m["generos"])) if ok}
        disponiveis = [f for f in populares[:600] if f not in rascunho]
        achados = sorted(disponiveis, key=lambda f: (f not in do_genero, -contagem.get(f, 0)))[:limite]
    for f in achados:
        with st.container(key=f"cartao_busca_{f}"):
            c1, c2, c3 = st.columns([0.9, 3, 2.4], vertical_alignment="center")
            with c1:
                md(miniatura(base, f))
            c2.markdown(f'<div style="font-size:14px;font-weight:600">{esc(rotulo_filme(base, f))}</div>', unsafe_allow_html=True)
            if c3.button("+ Adicionar", key=f"{chave}_add_{f}", use_container_width=True):
                rascunho[f] = 4.0
                if busca.strip():
                    st.session_state[f"{chave}_versao"] = versao + 1  # limpa a busca
                st.rerun()
    if not busca.strip() and st.button("Mostrar mais filmes", key=f"{chave}_mais", use_container_width=True):
        st.session_state[f"{chave}_limite"] = limite + 8
        st.rerun()



def _perfil_exemplo(base) -> dict[int, float]:
    """Copia 10 avaliações de um usuário aleatório da MovieLens (só para demonstração)."""
    rng = np.random.default_rng()
    por_usuario = base.avaliacoes.groupby("userId")
    candidatos = [u for u, n in por_usuario.size().items() if n >= 20]
    amostra = por_usuario.get_group(int(rng.choice(candidatos))).sample(10, random_state=int(rng.integers(1_000_000)))
    return {int(m): float(r) for m, r in zip(amostra["movieId"], amostra["rating"])}


# ----------------------------------------------------------------- 3. como o grupo decide
def tela_estrategia() -> None:
    cabecalho("estrategia")
    titulo("Como o grupo<br>decide?", "Escolha o que ver e como equilibrar os gostos.")

    tipo = st.segmented_control("O que vocês querem ver?", ["Filme", "Série", "Ambos"],
                                default=st.session_state["tipo_sessao"], key="w_tipo", width="stretch")
    _guardar("tipo_sessao", tipo)
    if st.session_state["tipo_sessao"] != "Filme":
        st.info("Séries e doramas ainda não entram nas recomendações: a base MovieLens só tem filmes. Vamos sugerir filmes.")

    estrategia = st.segmented_control("Estratégia do grupo", list(ESTRATEGIAS), format_func=lambda e: ESTRATEGIAS[e].split(" (")[0],
                                      default=st.session_state["estrategia"], key="w_estrategia", width="stretch")
    _guardar("estrategia", estrategia)
    st.caption(DESCRICOES[st.session_state["estrategia"]])
    votacao_real = False
    if st.session_state["estrategia"] == "maioria":
        modo = st.segmented_control(
            "Como vai ser a votação?", OPCOES_VOTACAO, default=st.session_state["modo_votacao"], key="w_modo_votacao", width="stretch"
        )
        _guardar("modo_votacao", modo)
        votacao_real = st.session_state["modo_votacao"] == OPCOES_VOTACAO[1]
        if votacao_real:
            st.caption("O app separa as melhores opções para o grupo e cada pessoa vota no filme que mais quer ver.")
            if len(membros()) < 2:
                st.info("Para votar, o grupo precisa de pelo menos 2 pessoas. Adicione alguém na tela do grupo.")
                votacao_real = False
        else:
            st.caption("O app vota por vocês, usando a nota que ele prevê para cada pessoa.")

    filtro = st.segmented_control("Filmes sugeridos", OPCOES_FILTRO, default=st.session_state["so_disponiveis"],
                                  key="w_filtro", width="stretch")
    _guardar("so_disponiveis", filtro)
    k = st.number_input("Quantos filmes sugerir", min_value=1, max_value=20, step=1, value=int(st.session_state["k"]), key="w_k")
    _guardar("k", int(k))

    if votacao_real:
        if st.button("Ir para a votação →", type="primary", use_container_width=True, key="ir_votacao_direto"):
            if st.session_state["so_disponiveis"] == OPCOES_FILTRO[0] and not st.session_state["assinaturas"]:
                st.warning("Escolha pelo menos um streaming na tela do grupo, ou mostre todos os filmes.")
                return
            recs = _gerar("maioria", max(2, st.session_state["k"]))
            if len(recs) < 2:
                st.warning("Não há opções suficientes com esses filtros. Tente outro streaming ou mostre todos os filmes.")
                return
            st.session_state["previsoes"] = {r.movie_id: r.notas_membros for r in recs}
            ir("votacao", opcoes=[r.movie_id for r in recs], visita=time.time())
    elif st.button("Ver recomendações →", type="primary", use_container_width=True, key="ir_resultado"):
        ir("resultado")


# ----------------------------------------------------------------- 4. o filme de hoje
def _gerar(estrategia: str, k: int):
    base, modelo, contagem, _ = recursos()
    lista = membros()
    notas = [
        aplicar_bonus_generos(modelo.prever_pessoa_nova(m["avaliacoes"]), modelo, base, m["generos"])
        for m in lista
    ]
    ja_vistos = set().union(*(m["avaliacoes"].keys() for m in lista))
    filtro = set(st.session_state["assinaturas"]) if st.session_state["so_disponiveis"] == OPCOES_FILTRO[0] else None
    return recomendar_para_grupo(
        modelo, base, notas, ja_vistos, estrategia, k=k, assinaturas=filtro,
        min_avaliacoes=5 if base.exemplo else 10, contagem=contagem,
    )


def onde_assistir(rec, assinaturas: set[str]) -> str:
    do_grupo = sorted(rec.streamings & assinaturas)
    if do_grupo:
        return chips(do_grupo, destaque=set(do_grupo))
    if rec.streamings:
        return f'<span style="font-size:13px;color:var(--mut)">Só em {esc(", ".join(sorted(rec.streamings)))} (o grupo não assina)</span>'
    return '<span style="font-size:13px;color:var(--mut)">Não está em streaming de assinatura no Brasil</span>'


def tela_resultado() -> None:
    base, *_ = recursos()
    cabecalho("resultado")
    filtrando = st.session_state["so_disponiveis"] == OPCOES_FILTRO[0]
    if filtrando and not st.session_state["assinaturas"]:
        st.warning("Escolha pelo menos um streaming que o grupo assina.")
        if st.button("Escolher streamings", type="primary", use_container_width=True):
            ir("grupo", empilhar=False)
        return

    estrategia = st.session_state["estrategia"]
    recs = _gerar(estrategia, st.session_state["k"])
    nomes = [m["nome"] for m in membros()]
    st.session_state["previsoes"] = {r.movie_id: r.notas_membros for r in recs}
    assinaturas = set(st.session_state["assinaturas"])

    c1, c2 = st.columns([1, 1.25], vertical_alignment="center")
    c1.markdown('<p class="cq-sobrancelha">O filme de hoje</p>', unsafe_allow_html=True)
    with c2:
        if st.button(ESTRATEGIAS[estrategia].split(" (")[0], key="trocar_estrategia", use_container_width=True):
            voltar()
    if not recs:
        st.warning("Nenhum filme encontrado com esses filtros. Tente outro streaming ou mostre todos os filmes.")
        return

    top = recs[0]
    with st.container(key="cartao_top"):
        md(poster(base, top.movie_id, altura=170, tamanho_titulo=48))
        generos = ", ".join(generos_do_filme(base, top.movie_id)[:3])
        md(
            f'<div style="display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:12px">'
            f'<div><div style="font-size:17px;font-weight:700">{esc(rotulo_filme(base, top.movie_id))}</div>'
            f'<div style="font-size:13px;color:var(--mut)">{esc(generos)}</div></div></div>'
            f'<div style="margin-top:10px">{onde_assistir(top, assinaturas)}</div>'
            f'<div style="font-size:12px;color:var(--mut);margin-top:8px">Nota prevista para cada pessoa</div>'
            f'{barras_notas(nomes, top.notas_membros)}'
            f'<div style="display:flex;justify-content:space-between;align-items:baseline;margin-top:4px">'
            f'<span style="font-size:13px;color:var(--mut)">Média do grupo</span>'
            f'<span class="cq-numero" style="font-size:28px;color:var(--acc)">{nota_br(top.media_grupo)}</span></div>'
        )
        if st.button("Trailer, elenco e onde assistir  ›", key=f"detalhes_{top.movie_id}", use_container_width=True):
            ir("detalhes", movie_id=top.movie_id)

    botao_escolher(top.movie_id, "resultado")
    if len(recs) > 1 and len(membros()) > 1:
        if st.button("Votar entre as opções", key="ir_votacao", icon=":material/how_to_vote:", use_container_width=True):
            ir("votacao", opcoes=[r.movie_id for r in recs], visita=time.time())
    link = base.detalhes_do_filme(top.movie_id).get("link_justwatch")
    do_grupo = sorted(top.streamings & assinaturas)
    if link and do_grupo:
        st.link_button("Consultar onde assistir", link, icon=":material/open_in_new:", use_container_width=True)

    if len(recs) > 1:
        md('<h2 style="margin:20px 0 14px">Outras opções</h2>')
    for r in recs[1:]:
        with st.container(key=f"cartao_outro_{r.movie_id}"):
            c1, c2, c3 = st.columns([1.1, 4, 1.4], vertical_alignment="center")
            with c1:
                md(miniatura(base, r.movie_id))
            with c2:
                md(
                    f'<div style="font-size:14px;font-weight:600">{esc(rotulo_filme(base, r.movie_id))}</div>'
                    f'<div style="font-size:12px;color:var(--mut)">média {nota_br(r.media_grupo)} · {esc(", ".join(sorted(r.streamings & assinaturas)) or "fora das assinaturas")}</div>'
                )
            with c3:
                if st.button("Ver", key=f"ver_{r.movie_id}", use_container_width=True):
                    ir("detalhes", movie_id=r.movie_id)

    with st.expander("Comparar as três estratégias"):
        for chave, nome in ESTRATEGIAS.items():
            st.markdown(f"**{nome}**")
            for pos, r in enumerate(_gerar(chave, 3), start=1):
                st.markdown(f"{pos}. {rotulo_filme(base, r.movie_id)} — menor nota {nota_br(min(r.notas_membros))}, média {nota_br(r.media_grupo)}")
    creditos(base)


# ----------------------------------------------------------------- votação de verdade
def tela_votacao() -> None:
    """Cada pessoa vota no filme que mais quer ver, entre as opções sugeridas."""
    base, *_ = recursos()
    opcoes = [m for m in st.session_state["params"].get("opcoes", []) if m in base.filmes.index]
    visita = st.session_state["params"].get("visita", 0)
    cabecalho("votacao")
    titulo("Hora de<br>votar", "Cada pessoa escolhe o filme que mais quer ver. Se der empate, vocês decidem como desempatar.")
    if not opcoes:
        st.info("Não há opções para votar. Gere as recomendações primeiro.")
        return

    pessoas = membros()
    votos: dict[str, int] = {}
    for i, p in enumerate(pessoas):
        with st.container(key=f"cartao_voto_{i}"):
            md(f'<div class="cq-linha-membro" style="margin-bottom:8px">{avatar(p["nome"], i, 34)}'
               f'<div style="font-size:15px;font-weight:700">Voto de {esc(p["nome"])}</div></div>')
            escolha = st.pills(
                f"Voto de {p['nome']}", opcoes, selection_mode="single", format_func=lambda m: rotulo_filme(base, m),
                key=f"voto_{visita}_{i}", label_visibility="collapsed",
            )
            if escolha is not None:
                votos[p["nome"]] = escolha

    faltam = [p["nome"] for p in pessoas if p["nome"] not in votos]
    if faltam:
        st.caption(f"Falta votar: {', '.join(faltam)}.")
    # o resultado continua na tela depois de apurado (por exemplo, ao tocar em "Vamos assistir este!")
    if st.button("Ver o resultado da votação", key="apurar", type="primary", use_container_width=True, disabled=not votos):
        st.session_state[f"apurado_{visita}"] = True
    if not st.session_state.get(f"apurado_{visita}") or not votos:
        return

    previsoes = st.session_state["previsoes"]
    contagem_votos = {m: list(votos.values()).count(m) for m in opcoes}
    media = {m: (sum(previsoes[m]) / len(previsoes[m]) if previsoes.get(m) else 0.0) for m in opcoes}
    ranking = sorted(opcoes, key=lambda m: -contagem_votos[m])
    total = len(votos)
    mais_votos = contagem_votos[ranking[0]]
    empatados = [m for m in ranking if contagem_votos[m] == mais_votos]

    md('<h2 style="margin:20px 0 12px">Resultado</h2>')
    _placar(base, ranking, contagem_votos, total)

    chave_desempate = f"desempate_{visita}"
    desempate = st.session_state.get(chave_desempate)
    if len(empatados) > 1 and desempate is None:
        nomes = ", ".join(rotulo_filme(base, m) for m in empatados)
        st.warning(f"Empate! {nomes} tiveram {mais_votos} {'voto' if mais_votos == 1 else 'votos'} cada. Como vocês querem desempatar?")
        ja_oferecidos = list(dict.fromkeys(st.session_state["params"].get("excluir", []) + opcoes))
        if st.button("Nova rodada só com os empatados", key="nova_rodada", type="primary", use_container_width=True):
            ir("votacao", empilhar=False, opcoes=empatados, excluir=ja_oferecidos, visita=time.time())
        if st.button("Nova rodada com outros filmes", key="nova_rodada_outros", icon=":material/autorenew:", use_container_width=True):
            novas = _novas_opcoes(ja_oferecidos, max(len(opcoes), 3))
            if len(novas) < 2:
                st.warning("Não há outros filmes suficientes com esses filtros. Tente mostrar todos os filmes ou outro streaming.")
            else:
                ir("votacao", empilhar=False, opcoes=novas, excluir=ja_oferecidos, visita=time.time())
        if st.button("Sortear entre os empatados", key="sortear", icon=":material/casino:", use_container_width=True):
            st.session_state[chave_desempate] = ("sorteio", random.choice(empatados))
            st.rerun()
        if st.button("Desempatar pela nota prevista do grupo", key="pela_nota", use_container_width=True):
            melhor = max(media[m] for m in empatados)
            finalistas = [m for m in empatados if abs(media[m] - melhor) < 0.05]
            if len(finalistas) == 1:
                st.session_state[chave_desempate] = ("nota", finalistas[0])
            else:  # notas praticamente iguais: sorteia entre eles, sem favorecer ninguém
                st.session_state[chave_desempate] = ("nota_sorteio", random.choice(finalistas))
            st.rerun()
        return

    if desempate:
        forma, vencedor = desempate
        explicacao = {
            "sorteio": "Desempate por sorteio entre os filmes empatados.",
            "nota": f"Desempate pela nota prevista do grupo ({nota_br(media[vencedor])}).",
            "nota_sorteio": "As notas previstas também empataram, então o app sorteou entre eles.",
        }[forma]
    else:
        vencedor = ranking[0]
        explicacao = f"{contagem_votos[vencedor]} de {total} votos."

    with st.container(key="cartao_vencedor"):
        md(poster(base, vencedor, altura=150, tamanho_titulo=40, rotulo="O grupo escolheu"))
        md(f'<div style="font-size:17px;font-weight:700;margin-top:10px">{esc(rotulo_filme(base, vencedor))}</div>'
           f'<div style="font-size:13px;color:var(--mut)">{esc(explicacao)}</div>')
    botao_escolher(vencedor, "votacao")


def _novas_opcoes(excluir: list[int], quantidade: int) -> list[int]:
    """Próximos filmes recomendados para o grupo, pulando os que já foram para votação."""
    fora = set(excluir)
    recs = [r for r in _gerar(st.session_state["estrategia"], quantidade + len(fora)) if r.movie_id not in fora][:quantidade]
    st.session_state["previsoes"].update({r.movie_id: r.notas_membros for r in recs})
    return [r.movie_id for r in recs]


def _placar(base, ranking: list[int], contagem_votos: dict[int, int], total: int) -> None:
    linhas = []
    for m in ranking:
        largura = contagem_votos[m] / total * 100 if total else 0
        linhas.append(
            f'<div class="cq-barra"><span class="nome" style="width:150px">{esc(rotulo_filme(base, m))}</span>'
            f'<div class="trilho"><div style="width:{largura:.0f}%;height:8px;border-radius:4px;background:var(--acc)"></div></div>'
            f'<span class="valor">{contagem_votos[m]}</span></div>'
        )
    md("".join(linhas))
