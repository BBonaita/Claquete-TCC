"""Claquete — recomendação de filmes para grupos.

Rode com:  streamlit run app.py
"""

import streamlit as st
import streamlit.components.v1 as components

from interface.base import LOGO, iniciar_estado, recursos, usuario
from interface.estilo import css
from interface.telas_conta import tela_assistidos, tela_cadastro, tela_generos
from interface.telas_filme import tela_detalhes
from interface.telas_historico import tela_grupos, tela_historico
from interface.telas_menu import tela_configuracoes, tela_menu
from interface.telas_sessao import tela_avaliar, tela_estrategia, tela_grupo, tela_resultado, tela_votacao

st.set_page_config(page_title="Claquete", page_icon=str(LOGO), layout="centered", initial_sidebar_state="collapsed")

TELAS = {
    "cadastro": tela_cadastro,
    "generos": tela_generos,
    "assistidos": tela_assistidos,
    "grupo": tela_grupo,
    "avaliar": tela_avaliar,
    "estrategia": tela_estrategia,
    "resultado": tela_resultado,
    "detalhes": tela_detalhes,
    "menu": tela_menu,
    "configuracoes": tela_configuracoes,
    "historico": tela_historico,
    "grupos": tela_grupos,
    "votacao": tela_votacao,
}

iniciar_estado()
st.markdown(css(st.session_state["tema"]), unsafe_allow_html=True)

# Avisa ao navegador que a página já está em português. Sem isso, o tradutor
# automático (Chrome/Edge) "traduz" os textos e troca, por exemplo, "Dorama" por "Drama".
SEM_TRADUCAO = """<script>
const d = window.parent.document;
d.documentElement.lang = "pt-BR";
d.documentElement.setAttribute("translate", "no");
d.documentElement.classList.add("notranslate");
d.body.classList.add("notranslate");
if (!d.querySelector('meta[name="google"]')) {
  const m = d.createElement("meta"); m.name = "google"; m.content = "notranslate"; d.head.appendChild(m);
}
</script>"""
with st.container(key="sem_traducao"):  # escondido pelo CSS; o script roda mesmo assim
    if hasattr(st, "iframe"):
        st.iframe(SEM_TRADUCAO, height=1)
    else:  # versões antigas do Streamlit
        components.html(SEM_TRADUCAO, height=0)

try:
    recursos()
except FileNotFoundError as erro:
    st.error(str(erro))
    st.stop()

tela = st.session_state["tela"]
if usuario() is None:
    tela = "cadastro"  # sem login, só a tela de acesso
elif tela == "cadastro":
    tela = "grupo"
TELAS.get(tela, tela_grupo)()
