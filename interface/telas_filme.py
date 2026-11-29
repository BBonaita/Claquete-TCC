"""Tela de detalhes do filme."""

from __future__ import annotations

import streamlit as st

from recomendador.dados import padronizar_provedor

from .base import recursos, usuario
from .componentes import barras_notas, cabecalho, chips, classificacao, creditos, esc, generos_do_filme, md, nota_br, poster
from .telas_sessao import botao_escolher, membros


def _duracao(minutos) -> str:
    if not minutos:
        return ""
    h, m = divmod(int(minutos), 60)
    return f"{h}h{m:02d}" if h else f"{m} min"


def tela_detalhes() -> None:
    base, *_ = recursos()
    movie_id = st.session_state["params"].get("movie_id")
    if movie_id is None or movie_id not in base.filmes.index:
        st.error("Filme não encontrado.")
        return
    filme = base.filmes.loc[movie_id]
    info = base.detalhes_do_filme(movie_id)
    assinaturas = set(st.session_state["assinaturas"])
    u = usuario()
    cabecalho("detalhes")

    # Trailer
    if info.get("trailer"):
        st.video(f"https://www.youtube.com/watch?v={info['trailer']}")
    else:
        md(poster(base, movie_id, altura=190, tamanho_titulo=40, rotulo="Trailer indisponível"))

    # Título, classificação e gêneros
    ano = f"{int(filme['ano'])}" if filme["ano"] == filme["ano"] and filme["ano"] else ""
    meta = " · ".join(p for p in [ano, _duracao(info.get("duracao"))] if p)
    md(
        f'<h1 style="margin:16px 0 8px;font-size:48px">{esc(filme["titulo"])}</h1>'
        f'<div style="display:flex;align-items:center;gap:10px;font-size:13px;color:var(--mut);margin-bottom:10px">'
        f'{classificacao(info.get("classificacao"))}<span>{esc(meta)}</span></div>'
        f'<div style="margin-bottom:6px">{chips(generos_do_filme(base, movie_id))}</div>'
    )

    botao_escolher(movie_id, "detalhes")

    # Notas
    previsao = st.session_state["previsoes"].get(movie_id)
    c1, c2 = st.columns(2)
    with c1:
        if info.get("nota_tmdb"):
            votos = info.get("votos") or 0
            votos_txt = f"{votos / 1000:.1f} mil".replace(".", ",") if votos >= 1000 else str(votos)
            md(
                '<div class="cq-cartao"><span style="font-size:12px;color:var(--mut)">Nota do público</span><br>'
                f'<span class="cq-numero" style="font-size:34px">{nota_br(info["nota_tmdb"])}</span>'
                f'<span style="font-size:16px;color:var(--mut)"> /10</span><br>'
                f'<span style="font-size:11px;color:var(--mut)">TMDB · {votos_txt} votos</span></div>'
            )
    with c2:
        if previsao:
            md(
                '<div class="cq-cartao destaque"><span style="font-size:12px">Previsão para o grupo</span><br>'
                f'<span class="cq-numero" style="font-size:34px;color:var(--acc)">{nota_br(sum(previsao) / len(previsao))}</span>'
                f'<span style="font-size:16px"> /5</span><br><span style="font-size:11px">{len(previsao)} pessoas</span></div>'
            )
    if previsao:
        md('<div style="height:10px"></div>')
        with st.expander("Nota prevista para cada pessoa"):
            md(barras_notas([m["nome"] for m in membros()][: len(previsao)], previsao))

    if isinstance(filme["sinopse"], str) and filme["sinopse"]:
        st.markdown("## Sinopse")
        st.markdown(filme["sinopse"])
    if info.get("diretores"):
        st.markdown("## Direção")
        st.markdown(f"**{' e '.join(info['diretores'])}**")
    if info.get("elenco"):
        st.markdown("## Elenco")
        pessoas = "".join(
            f'<div><div class="foto">{esc("".join(p[0] for p in nome.split()[:2]))}</div><span>{esc(nome)}</span></div>'
            for nome in info["elenco"][:8]
        )
        md(f'<div class="cq-elenco">{pessoas}</div>')

    # Onde assistir
    st.markdown("## Nos streamings")
    assinatura = sorted(base.streamings_do_filme(movie_id))
    aluguel = sorted({padronizar_provedor(p) for p in info.get("aluguel", []) + info.get("compra", [])} - set(assinatura))
    if not assinatura and not aluguel:
        st.caption("Não encontramos este filme em streaming no Brasil.")
    for s in assinatura:
        do_grupo = s in assinaturas
        md(
            f'<div class="cq-cartao{" destaque" if do_grupo else ""}" style="margin-bottom:8px">'
            f'<span style="font-size:15px;font-weight:700">{esc(s)}</span><br>'
            f'<span style="font-size:12px">Incluso na assinatura{" · vocês assinam" if do_grupo else ""}</span></div>'
        )
    if aluguel:
        md(
            '<div class="cq-cartao" style="margin-bottom:8px"><span style="font-size:15px;font-weight:700">'
            f'{esc(", ".join(aluguel))}</span><br><span style="font-size:12px;color:var(--mut)">Aluguel ou compra</span></div>'
        )
    if info.get("link_justwatch"):
        st.link_button("Ver todas as opções de onde assistir", info["link_justwatch"], use_container_width=True)

    st.markdown("## Nos cinemas")
    cidade = u.cidade if u and u.cidade else "sua cidade"
    destaque = u is not None and u.local == "No cinema"
    st.caption(f"📍 Perto de {cidade}" + (" · você prefere assistir no cinema" if destaque else ""))
    st.info(
        "Os horários das sessões ainda não aparecem aqui: não encontramos uma fonte pública e gratuita "
        "de programação dos cinemas do Brasil para integrar ao app."
    )
    creditos(base)
