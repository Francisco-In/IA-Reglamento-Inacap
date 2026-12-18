"""Estilos de TrabajandoChicos: paleta INACAP, modo claro y modo oscuro.

Streamlit no permite cambiar el tema desde el código, así que el modo oscuro se aplica
sobrescribiendo los colores con CSS según `st.session_state["modo_oscuro"]`.
"""
ROJO = "#ED1C24"        # rojo oficial INACAP (logo)
ROJO_OSC = "#C8151C"    # hover
NEGRO = "#231F20"       # gris oscuro del logo INACAP

CLARO = {
    "bg": "#F6F7F9", "card": "#FFFFFF", "text": NEGRO, "muted": "#5F6673",
    "border": "#E3E6EB", "input": "#FFFFFF", "soft": "#F1F2F5", "shadow": "0 2px 10px rgba(20,25,35,.06)",
    "user_bg": ROJO, "user_text": "#FFFFFF", "bot_bg": "#FFFFFF",
    "alta_bg": "#E4F6EA", "alta_tx": "#17733A", "alta_bd": "#A7DDB9",
    "media_bg": "#FFF5D9", "media_tx": "#855C00", "media_bd": "#EED38A",
    "baja_bg": "#FDE8EB", "baja_tx": "#A3132B", "baja_bd": "#F3B0BB",
    "aviso_bg": "#FFF8E6", "aviso_bd": "#F0DA9A", "info_bg": "#F1F3F6", "info_bd": "#DDE1E7",
    "ok": "#17733A", "bad": "#B3122D", "faq_bg": "#FDECEC", "faq_tx": "#B5121A", "faq_bd": "#F7B5B8",
}
OSCURO = {
    "bg": "#0F1218", "card": "#181C24", "text": "#E9EBEF", "muted": "#A2A9B5",
    "border": "#2A303B", "input": "#11151C", "soft": "#1F2430", "shadow": "0 2px 14px rgba(0,0,0,.35)",
    "user_bg": ROJO, "user_text": "#FFFFFF", "bot_bg": "#181C24",
    "alta_bg": "rgba(46,160,90,.16)", "alta_tx": "#7FDB9F", "alta_bd": "rgba(46,160,90,.45)",
    "media_bg": "rgba(230,180,40,.14)", "media_tx": "#F2CE6B", "media_bd": "rgba(230,180,40,.4)",
    "baja_bg": "rgba(230,60,80,.15)", "baja_tx": "#FF8C9C", "baja_bd": "rgba(230,60,80,.45)",
    "aviso_bg": "rgba(230,180,40,.10)", "aviso_bd": "rgba(230,180,40,.35)",
    "info_bg": "#1B2029", "info_bd": "#2A303B",
    "ok": "#7FDB9F", "bad": "#FF8C9C", "faq_bg": "rgba(237,28,36,.14)", "faq_tx": "#FF9AAA",
    "faq_bd": "rgba(237,28,36,.45)",
}


def css(oscuro: bool) -> str:
    c = OSCURO if oscuro else CLARO
    variables = ";".join(f"--{k.replace('_', '-')}:{v}" for k, v in c.items())
    return f"""
<style>
:root {{ {variables}; --rojo:{ROJO}; }}
html {{ font-size: 17.5px; }}

/* ---------- base ---------- */
.stApp, [data-testid="stAppViewContainer"] {{ background: var(--bg) !important; color: var(--text); }}
body [data-testid="stHeader"] {{ background: var(--card) !important; border-bottom: 1px solid var(--border); }}
body [data-testid="stHeader"] a, [data-testid="stHeader"] span, [data-testid="stHeader"] p {{ color: var(--text) !important; }}
body [data-testid="stBottom"], [data-testid="stBottom"] > div, [data-testid="stBottomBlockContainer"] {{ background: var(--bg) !important; }}
body [data-testid="stBottomBlockContainer"] {{ max-width: 1150px !important; margin: 0 auto !important; padding-left: 5rem !important; padding-right: 5rem !important; }}
.block-container {{ padding-top: 4.2rem; max-width: 1150px; }}
.stApp p, .stApp li, .stApp label, .stApp span, .stApp h1, .stApp h2, .stApp h3, .stApp h4,
body [data-testid="stMarkdownContainer"], [data-testid="stWidgetLabel"] p {{ color: var(--text); }}
body [data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {{ font-size: 1.06rem; line-height: 1.6; }}
body [data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] p, .stApp small {{ color: var(--muted) !important; font-size: .92rem; }}
h1, h2, h3, h4 {{ letter-spacing: -.01em; }}
hr {{ border-color: var(--border) !important; }}

/* ---------- encabezado rojo con el interruptor de modo oscuro ---------- */
.st-key-tc_header {{
  background: {ROJO};
  border-radius: 16px; padding: 16px 22px 18px; margin-bottom: 1.3rem;
  box-shadow: 0 6px 18px rgba(237,28,36,.22);
}}
.st-key-tc_header p, .st-key-tc_header span, .st-key-tc_header label {{ color: #fff !important; }}
.tc-brand {{ display:flex; align-items:center; gap:14px; }}
.tc-logo {{ background:#fff; color:{ROJO}; font-weight:800; border-radius:10px; width:44px; height:44px;
  display:flex; align-items:center; justify-content:center; font-size:1.35rem; }}
.tc-brand b {{ font-size:1.45rem; color:#fff; display:block; line-height:1.15; }}
.tc-brand small {{ color:rgba(255,255,255,.85) !important; font-size:.92rem; }}
.st-key-tc_header [data-testid="stCheckbox"] {{ justify-content:flex-end; display:flex; }}
.st-key-tc_header [data-testid="stCheckbox"] label > div:nth-child(2) {{ background: rgba(255,255,255,.35) !important; }}
.st-key-tc_header [data-testid="stCheckbox"] label:has(input:checked) > div:nth-child(2) {{ background: {NEGRO} !important; }}

/* ---------- tarjetas y bloques ---------- */
.tc-card, [data-testid="stForm"], .st-key-tc_login {{
  background: var(--card) !important; border: 1px solid var(--border) !important; border-radius: 16px;
  box-shadow: var(--shadow); padding: 18px 20px;
}}
.tc-kpi .tit {{ font-size:.9rem; color:var(--muted); }}
.tc-kpi .val {{ font-size:2.1rem; font-weight:750; color:var(--text); line-height:1.25; }}
.tc-kpi .val.ok {{ color: var(--ok); }}  .tc-kpi .val.bad {{ color: var(--bad); }}
.tc-kpi .pie {{ font-size:.85rem; color:var(--muted); }}
.tc-hero h1 {{ font-size: 2.3rem; text-align:center; margin-bottom:.3rem; color: var(--text); }}
.tc-hero p {{ text-align:center; color: var(--muted) !important; font-size: 1.15rem !important; }}

.tc-chip {{ display:inline-block; padding:4px 13px; border-radius:999px; font-size:.9rem; font-weight:600; margin:6px 6px 2px 0; }}
.tc-alta {{ background:var(--alta-bg); color:var(--alta-tx) !important; border:1px solid var(--alta-bd); }}
.tc-media {{ background:var(--media-bg); color:var(--media-tx) !important; border:1px solid var(--media-bd); }}
.tc-baja {{ background:var(--baja-bg); color:var(--baja-tx) !important; border:1px solid var(--baja-bd); }}
.tc-fuente {{ border:1px solid var(--border); border-left:4px solid var(--rojo); border-radius:10px; padding:9px 14px;
  margin:10px 0 4px; background:var(--soft); font-size:.98rem; color: var(--text); }}
.tc-aviso {{ background:var(--aviso-bg); border:1px solid var(--aviso-bd); border-radius:12px; padding:12px 16px; color: var(--text); }}
.tc-info {{ background:var(--info-bg); border:1px solid var(--info-bd); border-radius:12px; padding:12px 16px; color: var(--text); }}

/* ---------- chat ---------- */
body [data-testid="stChatMessage"] {{ background: var(--bot-bg); border:1px solid var(--border); border-radius:16px;
  box-shadow: var(--shadow); padding: 14px 18px; }}
body [data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]),
body [data-testid="stChatMessage"]:has(.tc-user) {{ background: var(--user-bg); border-color: transparent;
  margin-left: auto; width: 78%; box-sizing: border-box; }}
body [data-testid="stChatMessage"]:has(.tc-user) p, .tc-user {{ color: var(--user-text) !important; font-weight: 500; font-size: 1.06rem; }}
body [data-testid="stChatInput"], [data-testid="stChatInput"] > div {{ background: var(--input) !important; border-color: var(--border) !important; border-radius: 14px; }}
body [data-testid="stChatInput"] textarea {{ color: var(--text) !important; font-size: 1.05rem; }}
body [data-testid="stChatInput"] textarea::placeholder {{ color: var(--muted) !important; }}

/* ---------- controles ---------- */
.stButton > button, .stDownloadButton > button, [data-testid="stFormSubmitButton"] > button {{
  border-radius: 12px; font-weight: 600; font-size: 1rem; padding: .5rem 1rem; transition: all .15s ease; }}
body [data-testid="stBaseButton-secondary"], [data-testid="stBaseButton-secondaryFormSubmit"] {{
  background: var(--card) !important; color: var(--text) !important; border:1px solid var(--border) !important; }}
body [data-testid="stBaseButton-secondary"]:hover {{ border-color: var(--rojo) !important; color: var(--rojo) !important; }}
body [data-testid="stBaseButton-primary"], [data-testid="stBaseButton-primaryFormSubmit"] {{
  background: {ROJO} !important; border-color: {ROJO} !important; color:#fff !important;
  box-shadow: 0 4px 12px rgba(237,28,36,.25); }}
body [data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-primaryFormSubmit"] p {{ color:#fff !important; }}
body [data-testid="stBaseButton-primary"]:hover {{ background:{ROJO_OSC} !important; border-color:{ROJO_OSC} !important; }}
.st-key-faq button {{ background: var(--faq-bg) !important; color: var(--faq-tx) !important;
  border:1px solid var(--faq-bd) !important; border-radius: 999px !important; }}
.st-key-faq button p {{ color: var(--faq-tx) !important; white-space: normal !important; overflow: visible !important; text-overflow: clip !important; }}
.st-key-faq button {{ min-height: 3rem; height: auto; }}
.st-key-tc_feedback {{ display:flex; }}
.st-key-faq button:hover {{ filter: brightness(.97); transform: translateY(-1px); }}

body [data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="input"] input, [data-baseweb="textarea"],
textarea, [data-baseweb="base-input"] {{ background: var(--input) !important; color: var(--text) !important; border-color: var(--border) !important; }}
body [data-baseweb="select"] span, [data-baseweb="select"] div {{ color: var(--text) !important; }}
body [data-baseweb="popover"] ul, [data-baseweb="popover"] li, [data-baseweb="menu"] {{ background: var(--card) !important; color: var(--text) !important; }}
body [data-baseweb="popover"] li:hover {{ background: var(--soft) !important; }}
body [data-testid="stExpander"] details {{ background: var(--card); border:1px solid var(--border) !important; border-radius:12px; }}
body [data-testid="stExpander"] summary:hover p {{ color: var(--rojo) !important; }}
body [data-testid="stFileUploaderDropzone"] {{ background: var(--soft) !important; border-color: var(--border) !important; }}
body [data-testid="stMetric"] {{ background: var(--card); border:1px solid var(--border); border-radius:14px; padding:12px 16px; box-shadow: var(--shadow); }}
body [data-testid="stMetricValue"] {{ color: var(--text) !important; }}
body [data-testid="stSelectbox"] div:not([data-testid="stWidgetLabel"]):not([data-testid="stWidgetLabel"] div) {{
  background-color: var(--input) !important; color: var(--text) !important; }}
body [data-testid="stSelectbox"] > div > div {{ border-color: var(--border) !important; border-radius: 10px; }}
body [data-testid="stSelectbox"] *:not(svg):not(path) {{ color: var(--text) !important; }}
body [data-testid="stSelectbox"] svg {{ fill: var(--muted) !important; color: var(--muted) !important; }}
body [role="listbox"], [role="listbox"] li, [role="option"] {{ background: var(--card) !important; color: var(--text) !important; }}
body [role="option"]:hover, [role="option"][aria-selected="true"] {{ background: var(--soft) !important; }}
.tc-typing {{ display:inline-flex; gap:6px; align-items:center; padding:6px 2px; }}
.tc-typing span {{ width:9px; height:9px; border-radius:50%; background:var(--muted); opacity:.35;
  animation: tc-pulso 1.2s infinite ease-in-out; }}
.tc-typing span:nth-child(2) {{ animation-delay:.2s; }}  .tc-typing span:nth-child(3) {{ animation-delay:.4s; }}
.tc-typing small {{ margin-left:8px; color:var(--muted) !important; font-size:.92rem; }}
@keyframes tc-pulso {{ 0%,80%,100% {{ opacity:.25; transform:translateY(0); }} 40% {{ opacity:1; transform:translateY(-4px); }} }}
.tc-fb button {{ min-width: 3.2rem; }}
.tc-ok {{ background:var(--alta-bg); border:1px solid var(--alta-bd); color:var(--text); border-radius:12px; padding:12px 16px; margin:6px 0; }}
body [data-testid="stAlertContainer"] {{ background: var(--soft) !important; border:1px solid var(--border); border-left:4px solid var(--rojo); }}
body [data-testid="stAlertContainer"] p, body [data-testid="stAlertContainer"] div {{ color: var(--text) !important; }}
body [data-testid="stExpander"] summary, body [data-testid="stExpander"] summary:hover {{ background: var(--card) !important; color: var(--text) !important; }}
body [data-testid="stExpander"] summary p, body [data-testid="stExpander"] summary span {{ color: var(--text) !important; }}
body [data-testid="stExpanderDetails"] {{ background: var(--card) !important; }}
body [data-testid="stFileUploaderDropzone"] button {{ background: var(--card) !important; color: var(--text) !important; border-color: var(--border) !important; }}
body [data-testid="stTextInputRootElement"], body [data-testid="stTextInputRootElement"] input {{ background: var(--input) !important; color: var(--text) !important; }}
body [data-testid="stTooltipIcon"] svg {{ color: var(--muted) !important; }}
.tc-bar {{ display:flex; align-items:center; gap:12px; margin:10px 0; }}
.tc-bar .lab {{ width:150px; color:var(--text); font-size:1rem; }}
.tc-bar .track {{ flex:1; background:var(--soft); border-radius:999px; height:12px; overflow:hidden; border:1px solid var(--border); }}
.tc-bar .fill {{ background:{ROJO}; height:100%; border-radius:999px; }}
.tc-bar .pct {{ width:48px; text-align:right; color:var(--muted); font-size:.95rem; }}
body [data-testid="stAlert"] {{ border-radius: 12px; }}
body [data-testid="stRadio"] label p {{ font-size: 1.02rem; }}
</style>"""
