"""Cores dos temas e o CSS que dá ao Streamlit a cara do Claquete."""

import hashlib

TEMAS = {
    "noturno": {
        "fundo": "#101114", "sup": "#1A1C22", "sup2": "#22252D", "linha": "#2A2D35", "linha2": "#3A3E48",
        "texto": "#F3F1EC", "sec": "#C9CBD1", "mut": "#A7A9B0",
        "acc": "#F2B544", "acc_txt": "#1A1208", "acc_suave": "#241F14", "acc_suave_txt": "#E9D9B4",
        "perigo": "#FF8A80",
        "posters": ["#5A3B2E", "#2E4A55", "#4E3A5E", "#2F3B5C", "#2E5540", "#5A2E3A", "#6E5A1F", "#3F3A6E"],
        "avatares": ["#F2B544", "#7FB8F0", "#E89AB8", "#9AD8A6", "#C9A7F0", "#F0A07F"],
        "generos": ["#6B3A24", "#2E5540", "#5B3F6E", "#6E5A1F", "#3A3E48", "#2E4A55", "#6E3A5A",
                    "#5A2E3A", "#3F3A6E", "#1F4A5E", "#6E2E4A", "#2F3B5C", "#4A1F1F"],
    },
    "dia": {
        "fundo": "#FFF8EF", "sup": "#FFFFFF", "sup2": "#F3ECFF", "linha": "#EADFD3", "linha2": "#DCCFC2",
        "texto": "#1C1633", "sec": "#3B3550", "mut": "#615B73",
        "acc": "#6C3BFF", "acc_txt": "#FFFFFF", "acc_suave": "#EFE8FF", "acc_suave_txt": "#4B2BB8",
        "perigo": "#C42B1C",
        "posters": ["#E85D2A", "#1F7AE0", "#9C36B5", "#364FC7", "#12A15E", "#D6336C", "#0E9AA7", "#5B4BDB"],
        "avatares": ["#FFB000", "#4DABF7", "#F783AC", "#51CF66", "#B197FC", "#FF922B"],
        "generos": ["#E85D2A", "#12A15E", "#8E44E0", "#0E9AA7", "#3D4A6B", "#1F7AE0", "#D63384",
                    "#D6336C", "#5B4BDB", "#0B8BA8", "#C2255C", "#364FC7", "#B42318"],
    },
}

# Cor de cada streaming quando ele está selecionado: (fundo, texto)
CORES_STREAMING = {
    "Netflix": ("#E50914", "#FFFFFF"),
    "Prime Video": ("#00A8E1", "#0F171E"),
    "Max": ("#002BE7", "#FFFFFF"),
    "Disney+": ("#0B1D5C", "#FFFFFF"),  # azul-marinho, mais escuro que Max e Paramount+
    "Globoplay": ("#F2194E", "#FFFFFF"),
    "Apple TV+": ("#000000", "#FFFFFF"),
    "Paramount+": ("#0064FF", "#FFFFFF"),
    "MUBI": ("#001489", "#FFFFFF"),
    "Claro tv+": ("#DA291C", "#FFFFFF"),
    "Crunchyroll": ("#F47521", "#1A1208"),
}


# No modo noturno, o preto do Apple TV+ some no fundo escuro: usa um branco creme
CORES_STREAMING_NOTURNO = {"Apple TV+": ("#F3ECDD", "#1C1633")}

# Serviços menores e canais da Amazon (as "Amazon Channels") não têm cor própria aqui:
# cada um recebe uma cor fixa desta paleta, escolhida pelo nome, para ficarem diferentes entre si.
PALETA_OUTROS_STREAMINGS = [
    ("#7B2CBF", "#FFFFFF"), ("#2A9D8F", "#FFFFFF"), ("#E76F51", "#1A1208"), ("#3A86FF", "#FFFFFF"),
    ("#C1121F", "#FFFFFF"), ("#588157", "#FFFFFF"), ("#B5179E", "#FFFFFF"), ("#06D6A0", "#0B1D2A"),
    ("#1D3557", "#FFFFFF"), ("#8338EC", "#FFFFFF"), ("#EF476F", "#FFFFFF"), ("#118AB2", "#FFFFFF"),
    ("#6D597A", "#FFFFFF"), ("#BC6C25", "#FFFFFF"), ("#0F766E", "#FFFFFF"), ("#9D4EDD", "#FFFFFF"),
    ("#D00000", "#FFFFFF"), ("#4361EE", "#FFFFFF"), ("#386641", "#FFFFFF"), ("#F72585", "#FFFFFF"),
    ("#5E548E", "#FFFFFF"), ("#00B4D8", "#0B1D2A"), ("#9C6644", "#FFFFFF"), ("#3F37C9", "#FFFFFF"),
]


def cor_streaming(nome: str, nome_tema: str = "noturno", indice: int | None = None) -> tuple[str, str]:
    """(fundo, texto) do streaming: a cor do próprio serviço ou, para os outros, uma cor da paleta.

    `indice` é a posição do serviço na lista dos "outros": assim cada um ganha uma cor diferente.
    """
    if nome_tema == "noturno" and nome in CORES_STREAMING_NOTURNO:
        return CORES_STREAMING_NOTURNO[nome]
    if nome in CORES_STREAMING:
        return CORES_STREAMING[nome]
    if indice is None:
        indice = int(hashlib.md5(nome.encode("utf-8")).hexdigest(), 16)
    return PALETA_OUTROS_STREAMINGS[indice % len(PALETA_OUTROS_STREAMINGS)]


def css_streamings(chave_widget: str, provedores: list[str], nome_tema: str = "noturno") -> str:
    """Pinta cada pílula de streaming selecionada com a cor do próprio serviço."""
    regras = []
    outros = [p for p in provedores if p not in CORES_STREAMING]
    for i, nome in enumerate(provedores, start=1):
        fundo, texto = cor_streaming(nome, nome_tema, outros.index(nome) if nome in outros else None)
        alvo = f'.st-key-{chave_widget} button:nth-child({i})[aria-pressed="true"]'
        regras.append(
            f"{alvo} {{ background: {fundo} !important; border-color: {fundo} !important; box-shadow: 0 0 0 2px var(--fundo), 0 0 0 3px {fundo} !important; }}"
            f"{alvo} * {{ color: {texto} !important; }}"
        )
    return "<style>" + "".join(regras) + "</style>"


# Cores oficiais da classificação indicativa brasileira
CORES_CLASSIFICACAO = {
    "L": "#0C9447", "10": "#0F7DC2", "12": "#D9A400", "14": "#E67824", "16": "#D2232A", "18": "#1D1815",
}


def css(nome_tema: str) -> str:
    t = TEMAS[nome_tema]
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bebas+Neue&family=Inter:wght@400;500;600;700&display=swap');
:root {{
  --fundo:{t['fundo']}; --sup:{t['sup']}; --sup2:{t['sup2']}; --linha:{t['linha']}; --linha2:{t['linha2']};
  --texto:{t['texto']}; --sec:{t['sec']}; --mut:{t['mut']}; --acc:{t['acc']}; --acc-txt:{t['acc_txt']};
  --acc-suave:{t['acc_suave']}; --acc-suave-txt:{t['acc_suave_txt']}; --perigo:{t['perigo']};
}}
.stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{ background: var(--fundo) !important; color: var(--texto); }}
[data-testid="stHeader"] {{ display: none !important; }}
[data-testid="stToolbar"], [data-testid="stDecoration"], footer, #MainMenu {{ display: none !important; }}
[data-testid="stMainBlockContainer"], .block-container {{ max-width: 460px !important; padding: 1.4rem 1.1rem 3rem !important; }}
.stApp {{ font-family: Inter, system-ui, sans-serif; }}
.stApp p, .stApp li, .stApp label, [data-testid="stWidgetLabel"] p, [data-testid="stMarkdownContainer"] {{ color: var(--texto); }}
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p {{ color: var(--mut) !important; }}
.stApp h1, .stApp h2, .stApp h3 {{ font-family: 'Bebas Neue', 'Oswald', 'Arial Narrow', sans-serif !important; font-weight: 400 !important; letter-spacing: .5px; color: var(--texto) !important; line-height: .95 !important; padding: 0 !important; }}
.stApp h1 {{ font-size: 44px !important; }} .stApp h2 {{ font-size: 28px !important; margin-top: 12px !important; }} .stApp h3 {{ font-size: 22px !important; }}
[data-testid="stHeaderActionElements"] {{ display: none !important; }}
.stApp a {{ color: var(--acc); }}

/* Colunas lado a lado também no celular */
[data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap !important; gap: .6rem !important; }}
[data-testid="stColumn"] {{ min-width: 0 !important; }}

/* Botões */
[data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-secondaryFormSubmit"], .stLinkButton > a {{
  border-radius: 999px !important; min-height: 46px; background: var(--sup) !important; color: var(--texto) !important;
  border: 1px solid var(--linha) !important; box-shadow: none !important;
}}
[data-testid="stBaseButton-secondary"]:hover, [data-testid="stBaseButton-secondaryFormSubmit"]:hover {{ border-color: var(--acc) !important; color: var(--texto) !important; }}
[data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"], .stLinkButton > a[kind="primary"] {{
  border-radius: 999px !important; min-height: 54px; background: var(--acc) !important; color: var(--acc-txt) !important; border: 1px solid var(--acc) !important; box-shadow: none !important;
}}
.stApp button p, .stLinkButton > a p {{ color: inherit !important; font-weight: 600 !important; }}
[data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-primaryFormSubmit"] p {{ font-size: 16px; font-weight: 700 !important; }}
[data-testid="stBaseButton-primary"] *, [data-testid="stBaseButton-primaryFormSubmit"] *, .stLinkButton > a[kind="primary"] *,
[data-testid="stButtonGroup"] button[aria-pressed="true"] *, [data-testid="stButtonGroup"] button[aria-checked="true"] * {{ color: var(--acc-txt) !important; }}
.stApp button:disabled {{ opacity: .45 !important; cursor: not-allowed !important; }}
[data-testid="stBaseButton-tertiary"] {{ background: transparent !important; border: 0 !important; color: var(--acc) !important; min-height: 44px; }}
.stApp [data-testid="stBaseButton-tertiary"] p {{ color: var(--acc) !important; }}
[class*="st-key-nav_"] button {{ justify-content: flex-start !important; padding-left: 18px !important; }}
[class*="st-key-nav_"] button > div {{ justify-content: flex-start !important; gap: 12px; }}

/* Pílulas e controles segmentados */
[data-testid="stButtonGroup"] button {{
  background: var(--sup) !important; color: var(--sec) !important; border: 1px solid var(--linha) !important; min-height: 42px; box-shadow: none !important;
}}
[data-testid="stButtonGroup"] button[data-variant="pills"] {{ border-radius: 999px !important; padding: 0 16px !important; }}
[data-testid="stButtonGroup"] button[aria-pressed="true"], [data-testid="stButtonGroup"] button[aria-checked="true"] {{
  background: var(--acc) !important; color: var(--acc-txt) !important; border-color: var(--acc) !important;
}}
[data-testid="stButtonGroup"] button[aria-pressed="true"] p, [data-testid="stButtonGroup"] button[aria-checked="true"] p {{ font-weight: 700 !important; }}

/* Campos */
[data-testid="stTextInputRootElement"], [data-testid="stTextInputRootElement"] > div, [data-baseweb="select"] > div, [data-baseweb="textarea"] {{
  background: var(--sup) !important; border-color: var(--linha) !important; border-radius: 14px !important;
}}
.stApp input, .stApp textarea, [data-baseweb="select"] div {{ color: var(--texto) !important; -webkit-text-fill-color: var(--texto); background: transparent !important; }}
.stApp input::placeholder {{ color: var(--mut) !important; -webkit-text-fill-color: var(--mut); }}
[data-baseweb="select"] svg, [data-testid="stTextInputRootElement"] button {{ color: var(--mut) !important; }}
[data-testid="stTextInputRootElement"] [data-testid="stIconMaterial"], [data-testid="stTextInputRootElement"] svg {{ color: var(--sec) !important; fill: currentColor; opacity: 1 !important; }}
[data-baseweb="tag"], [data-tag] {{ background: var(--acc-suave) !important; border: 1px solid var(--acc) !important; }}
[data-baseweb="tag"] span, [data-tag] span, [data-tag] button {{ color: var(--acc-suave-txt) !important; }}
/* listas suspensas, número e campos preenchidos pelo navegador, nos dois temas */
[data-testid="stSelectbox"] div:has(> input), [data-testid="stSelectbox"] [data-baseweb="select"] > div,
[data-testid="stMultiSelect"] div:has(> [data-testid="stMultiSelectTagsContainer"]),
[data-testid="stNumberInputContainer"] {{
  background: var(--sup) !important; border-color: var(--linha) !important; border-radius: 14px !important; color: var(--texto) !important;
}}
[data-testid="stNumberInputContainer"] button {{ background: transparent !important; color: var(--texto) !important; }}
[data-testid="stNumberInputContainer"] button:hover {{ background: var(--acc-suave) !important; }}
[data-testid$="Dropdown"], [role="listbox"] {{ background: var(--sup) !important; }}
[role="option"], [role="option"] * {{ color: var(--texto) !important; }}
[role="option"]:hover, [role="option"][aria-selected="true"] {{ background: var(--acc-suave) !important; }}
.stApp input:-webkit-autofill, .stApp input:-webkit-autofill:hover, .stApp input:-webkit-autofill:focus {{
  -webkit-box-shadow: 0 0 0 1000px var(--sup) inset !important; -webkit-text-fill-color: var(--texto) !important; caret-color: var(--texto);
}}
[data-baseweb="popover"] ul, [data-baseweb="popover"] li, [data-baseweb="menu"] {{ background: var(--sup) !important; color: var(--texto) !important; }}
[data-testid="stForm"] {{ border: 0 !important; padding: 0 !important; }}
[data-testid="stCheckbox"] label span {{ border-color: var(--linha2) !important; }}

/* Cartões (st.container com key "cartao...") */
[class*="st-key-cartao"] {{ background: var(--sup) !important; border: 1px solid var(--linha) !important; border-radius: 18px !important; padding: 14px !important; }}
[class*="st-key-cartao"][class*="destaque"] {{ background: var(--acc-suave) !important; border-color: var(--acc) !important; }}
[data-testid="stExpander"] details {{ background: var(--sup); border-color: var(--linha) !important; border-radius: 16px; }}
[data-testid="stExpander"] summary p, [data-testid="stExpander"] summary svg {{ color: var(--texto) !important; font-weight: 600; }}
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary:hover, [data-testid="stExpanderDetails"] {{ background: var(--sup) !important; color: var(--texto) !important; }}
[data-testid="stExpander"] summary:hover p {{ color: var(--acc) !important; }}
[data-testid="stAlert"] {{ border-radius: 14px; }}
[data-testid="stAlertContainer"] {{ background: var(--acc-suave) !important; border: 1px solid var(--acc) !important; border-radius: 14px !important; }}
[data-testid="stAlertContainer"] p, [data-testid="stAlertContainer"] div, [data-testid="stAlertContainer"] svg {{ color: var(--acc-suave-txt) !important; }}
[data-testid="stToast"] {{ background: var(--sup) !important; border: 1px solid var(--linha) !important; box-shadow: 0 8px 24px rgba(0,0,0,.25) !important; }}
[data-testid="stToast"] p, [data-testid="stToast"] div, [data-testid="stToast"] button {{ color: var(--texto) !important; }}
hr {{ border-color: var(--linha) !important; margin: 1rem 0 !important; }}

/* Respiro entre títulos, rótulos e campos */
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] {{ gap: 1.15rem; }}
[data-testid="stWidgetLabel"] {{ margin-bottom: .5rem !important; }}
[data-testid="stWidgetLabel"] p {{ font-size: 14px !important; font-weight: 600 !important; }}
.stApp h2, .stApp h3 {{ margin-bottom: .6rem !important; }}
[data-testid="InputInstructions"] {{ display: none !important; }}
.st-key-sem_traducao, [data-testid="stElementContainer"]:has(.st-key-sem_traducao) {{ display: none !important; }}

/* Gêneros em círculos (primeiro acesso) */
[class*="st-key-genero_"] {{ position: relative; }}
[class*="st-key-genero_"] button {{
  aspect-ratio: 1 / 1; border-radius: 50% !important; border: 3px solid transparent !important; padding: 6px !important; min-height: 0 !important;
}}
[class*="st-key-genero_"] button p {{ font-family: 'Bebas Neue', 'Arial Narrow', sans-serif !important; font-size: 19px !important; font-weight: 400 !important; line-height: .95; color: #FFFFFF !important; text-align: center; white-space: normal; word-break: keep-all; overflow-wrap: normal; }}
[class*="st-key-genero_"][class*="_on"] button {{ border-color: var(--acc) !important; }}
[class*="st-key-genero_"][class*="_on"]::after, [class*="st-key-filme_"][class*="_on"]::after {{
  content: "✓"; position: absolute; top: 2px; right: 2px; width: 26px; height: 26px; border-radius: 13px; background: var(--acc);
  color: var(--acc-txt); font-weight: 800; font-size: 14px; display: flex; align-items: center; justify-content: center; pointer-events: none;
}}

/* Pôsteres clicáveis (filmes assistidos) */
[class*="st-key-filme_"] {{ position: relative; }}
[class*="st-key-filme_"] button {{
  height: 136px; border-radius: 12px !important; border: 3px solid transparent !important; padding: 10px !important;
  align-items: flex-end !important; justify-content: flex-start !important; text-align: left;
}}
[class*="st-key-filme_"] button > div {{ width: 100%; justify-content: flex-start !important; }}
[class*="st-key-filme_"] button::before {{ content: "FILME"; position: absolute; top: 10px; left: 10px; font-size: 9px; font-weight: 600; letter-spacing: 1.2px; color: rgba(255,255,255,.8); }}
[class*="st-key-filme_"] button p {{ font-family: 'Bebas Neue', 'Arial Narrow', sans-serif !important; font-size: 18px !important; font-weight: 400 !important; line-height: .95; color: #FFFFFF !important; text-align: left; white-space: normal; text-shadow: 0 1px 3px rgba(0,0,0,.5); }}
[class*="st-key-filme_"][class*="_on"] button {{ border-color: var(--acc) !important; }}
[class*="st-key-filme_"][class*="_on"]::after {{ top: 6px; right: 6px; }}

/* Peças do Claquete */
.cq-marca {{ display:flex; align-items:center; gap:8px; }}
.cq-marca img {{ width:38px; height:38px; object-fit:contain; }}
.cq-marca span {{ font-family:'Bebas Neue',sans-serif; font-size:26px; letter-spacing:1.5px; line-height:1; color:var(--texto); }}
.cq-sobrancelha {{ font-size:12px; font-weight:600; letter-spacing:2px; text-transform:uppercase; color:var(--acc); margin:0; }}
.cq-sub {{ font-size:14px; line-height:1.45; color:var(--mut); margin:0; }}
.cq-poster {{ border-radius:14px; overflow:hidden; position:relative; display:flex; flex-direction:column; justify-content:space-between; padding:12px; box-sizing:border-box; }}
.cq-poster img {{ position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }}
.cq-poster .rot {{ font-size:10px; font-weight:600; letter-spacing:1.5px; text-transform:uppercase; color:rgba(255,255,255,.8); }}
.cq-poster .tit {{ font-family:'Bebas Neue',sans-serif; line-height:.95; color:#FFFFFF; }}
.cq-chip {{ display:inline-block; font-size:12px; font-weight:600; padding:5px 12px; border-radius:14px; background:var(--sup); border:1px solid var(--linha); color:var(--texto); margin:0 6px 6px 0; }}
.cq-chip.acc {{ background:var(--acc); border-color:var(--acc); color:var(--acc-txt); font-weight:700; }}
.cq-linha-membro {{ display:flex; align-items:center; gap:12px; }}
.cq-avatar {{ border-radius:50%; display:flex; align-items:center; justify-content:center; font-weight:700; color:#1C1633; flex-shrink:0; }}
.cq-barra {{ display:flex; align-items:center; gap:10px; margin:6px 0; font-size:13px; }}
.cq-barra .nome {{ width:56px; font-weight:600; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }}
.cq-barra .trilho {{ flex-grow:1; height:8px; border-radius:4px; background:var(--linha); overflow:hidden; }}
.cq-barra .valor {{ width:30px; text-align:right; font-weight:600; }}
.cq-numero {{ font-family:'Bebas Neue',sans-serif; line-height:1; }}
.cq-cartao {{ background:var(--sup); border:1px solid var(--linha); border-radius:16px; padding:14px; }}
.cq-cartao.destaque {{ background:var(--acc-suave); border-color:var(--acc); }}
.cq-cartao.destaque, .cq-cartao.destaque span {{ color:var(--acc-suave-txt); }}
.cq-elenco {{ display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); gap:10px; text-align:center; }}
.cq-elenco div.foto {{ width:58px; height:58px; border-radius:50%; margin:0 auto 6px; background:var(--linha); color:var(--sec); display:flex; align-items:center; justify-content:center; font-weight:700; }}
.cq-elenco span {{ font-size:12px; font-weight:600; line-height:1.3; }}
.cq-classif {{ display:inline-flex; width:28px; height:28px; border-radius:6px; align-items:center; justify-content:center; color:#FFFFFF; font-weight:700; font-size:14px; }}
.cq-etapa {{ display:flex; align-items:center; gap:6px; justify-content:center; height:46px; font-size:12px; font-weight:600; color:var(--mut); }}
.cq-etapa i {{ display:inline-block; width:20px; height:6px; border-radius:3px; background:var(--linha); }}
.cq-etapa i.on {{ background:var(--acc); }}
.cq-creditos {{ font-size:11px; color:var(--mut); line-height:1.5; margin-top:24px; }}
</style>
"""
