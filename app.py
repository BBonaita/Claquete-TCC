"""Claquete — recomendação de filmes para grupos.

Rode com:  streamlit run app.py
"""

import json
import streamlit as st
import streamlit.components.v1 as components

from interface.base import COOKIE_SESSAO, LOGO, iniciar_estado, recursos, restaurar_sessao, usuario
from interface.telas_amigos import tela_amigos
from interface.estilo import css
from interface.telas_conta import tela_assistidos, tela_cadastro, tela_codigo_recuperacao, tela_generos, tela_recuperar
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
    "amigos": tela_amigos,
    "recuperar": tela_recuperar,
    "codigo_recuperacao": tela_codigo_recuperacao,
}
SEM_LOGIN = ("cadastro", "recuperar")  # telas que abrem sem estar conectado

iniciar_estado()
restaurar_sessao()  # "manter conectado": volta para a conta se o site foi fechado sem querer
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

# Botão "voltar" do celular (e do navegador): em vez de sair do app, faz o mesmo que o
# "← Voltar" da tela (ou fecha o menu). Na tela inicial, avisa e só sai no segundo toque.
# O código é colocado na própria página (não no iframe) para continuar valendo entre as telas.
VOLTAR_DO_CELULAR = r"""
(function () {
  if (window.__claqueteVoltar) return;
  window.__claqueteVoltar = true;
  let temGuarda = false;
  let sairAte = 0;
  function botaoVoltar() {
    return document.querySelector('.st-key-fechar_menu button')
        || document.querySelector('[class*="st-key-voltar_"] button');
  }
  function proteger() {
    if (temGuarda || Date.now() < sairAte) return;
    history.pushState({ claquete: true }, "", location.href);
    temGuarda = true;
  }
  function aviso(texto) {
    let a = document.getElementById("claquete-aviso-sair");
    if (!a) {
      a = document.createElement("div");
      a.id = "claquete-aviso-sair";
      a.style.cssText = "position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:999999;"
        + "background:#1A1C22;color:#F3F1EC;border:1px solid #2A2D35;border-radius:22px;padding:10px 18px;"
        + "font:600 14px/1.3 'Source Sans Pro',sans-serif;box-shadow:0 6px 20px rgba(0,0,0,.35);"
        + "pointer-events:none;transition:opacity .3s;max-width:88vw;text-align:center";
      document.body.appendChild(a);
    }
    a.textContent = texto;
    a.style.opacity = "1";
    clearTimeout(a._t);
    a._t = setTimeout(function () { a.style.opacity = "0"; }, 2200);
  }
  window.addEventListener("popstate", function () {
    temGuarda = false;
    const b = botaoVoltar();
    if (b) {
      b.click();
      setTimeout(proteger, 300);
    } else {
      sairAte = Date.now() + 2500;
      aviso("Toque em voltar de novo para sair do Claquete");
      setTimeout(proteger, 2600);
    }
  });
  setInterval(proteger, 800);
  proteger();
})();
"""
SEM_TRADUCAO = SEM_TRADUCAO.replace(
    "</script>",
    "if (!d.getElementById('claquete-voltar')) {\n"
    "  const s = d.createElement('script'); s.id = 'claquete-voltar';\n"
    f"  s.textContent = {json.dumps(VOLTAR_DO_CELULAR)};\n"
    "  d.head.appendChild(s);\n"
    "}\n</script>",
)


def cookie_sessao() -> str:
    """Grava (ou apaga) o cookie da sessão na página do app. Só o servidor sabe a que conta o token pertence."""
    token = st.session_state.get("token_sessao") if usuario() is not None else None
    if token:
        valor = f"{COOKIE_SESSAO}={token}; Max-Age={30 * 24 * 3600}; Path=/; SameSite=Lax"
    else:
        valor = f"{COOKIE_SESSAO}=; Max-Age=0; Path=/; SameSite=Lax"
    return (
        "<script>const d = window.parent.document;"
        f"d.cookie = {json.dumps(valor)} + (window.parent.location.protocol === 'https:' ? '; Secure' : '');"
        "</script>"
    )


with st.container(key="sem_traducao"):  # escondido pelo CSS; o script roda mesmo assim
    if hasattr(st, "iframe"):
        st.iframe(SEM_TRADUCAO, height=1)
        st.iframe(cookie_sessao(), height=1)
    else:  # versões antigas do Streamlit
        components.html(SEM_TRADUCAO, height=0)
        components.html(cookie_sessao(), height=0)

try:
    recursos()
except FileNotFoundError as erro:
    st.error(str(erro))
    st.stop()

tela = st.session_state["tela"]
if usuario() is None:
    tela = tela if tela in SEM_LOGIN else "cadastro"  # sem login, só as telas de acesso
elif tela in SEM_LOGIN:
    tela = "grupo"
TELAS.get(tela, tela_grupo)()
