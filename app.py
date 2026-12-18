"""TrabajandoChicos · Tu asistente del Reglamento Académico INACAP.

Ejecutar con:  streamlit run app.py
Pantallas (mockups EV3): Inicio · Consultar (ingreso + resultado + encuesta) · Historial · Admin.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
import streamlit as st

import config
import db
from rag import MotorRAG, Resultado, estado_ollama, leer_meta_indice

st.set_page_config(page_title="TrabajandoChicos", page_icon="🎓", layout="wide")
db.init()

import html
import json
import re

import tema



FAQ = [
    "¿Con qué nota apruebo una asignatura?",
    "¿Cómo justifico una inasistencia?",
    "¿Cómo pido revisión de una nota?",
    "¿Qué pasa si repruebo dos veces un ramo?",
]

ss = st.session_state
ss.setdefault("historial", [])     # lista de dicts con cada consulta de esta sesión
ss.setdefault("pendiente", None)   # pregunta frecuente elegida en Inicio
ss.setdefault("admin", False)
ss.setdefault("modo_oscuro", False)
ss.setdefault("en_proceso", None)  # pregunta que la IA está respondiendo
st.markdown(tema.css(ss.modo_oscuro), unsafe_allow_html=True)


def _cambiar_modo():
    ss.modo_oscuro = ss._toggle_oscuro


def header():
    """Banda roja con la marca y, arriba a la derecha, el interruptor de modo oscuro."""
    with st.container(key="tc_header"):
        marca, interruptor = st.columns([5, 1.3], vertical_alignment="center")
        marca.markdown('<div class="tc-brand"><div class="tc-logo">TC</div><div>'
                       '<b>TrabajandoChicos</b><small>Tu asistente del Reglamento Académico INACAP</small>'
                       '</div></div>', unsafe_allow_html=True)
        interruptor.toggle("🌙 Modo oscuro", value=ss.modo_oscuro, key="_toggle_oscuro",
                           on_change=_cambiar_modo)


@st.cache_resource(show_spinner="Cargando el índice del reglamento…")
def motor() -> MotorRAG:
    return MotorRAG()


def chip(confianza: str, extra: str = "") -> str:
    textos = {"alta": "● Confianza alta", "media": "● Confianza media",
              "baja": "● Confianza baja · no se responde"}
    return f'<span class="tc-chip tc-{confianza}">{textos[confianza]}{extra}</span>'


# ==========================================================================
# Pantalla 1 · Inicio
# ==========================================================================
def pagina_inicio():
    header()
    _, centro, _ = st.columns([1, 3, 1])
    with centro:
        st.markdown('<div class="tc-hero"><h1>¡Hola! 👋 ¿Qué quieres saber del reglamento?</h1>'
                    '<p>Respondo tus dudas sobre el Reglamento Académico de INACAP y siempre te '
                    'muestro el artículo de donde saqué la información.</p></div>',
                    unsafe_allow_html=True)
        st.write("")
        st.markdown("<p style='text-align:center;font-weight:600'>Preguntas frecuentes</p>",
                    unsafe_allow_html=True)
        with st.container(key="faq"):
            cols = st.columns(2)
            for i, q in enumerate(FAQ):
                if cols[i % 2].button(q, key=f"faq{i}", use_container_width=True):
                    ss.pendiente = q
                    st.switch_page(PAG_CONSULTAR)
        st.write("")
        if st.button("Comenzar consulta", type="primary", use_container_width=True):
            st.switch_page(PAG_CONSULTAR)
        st.write("")
        st.markdown('<div class="tc-info">🔒 <b>Sin registro ni login.</b> No pedimos RUT ni correo '
                    'y no guardamos tus conversaciones en ningún servidor.</div>',
                    unsafe_allow_html=True)
        st.write("")
        st.markdown(f'<div class="tc-aviso">⚠️ Las respuestas son orientativas. Ante una duda '
                    f'importante, confirma en {config.CONTACTO_DERIVACION}.</div>',
                    unsafe_allow_html=True)
        st.caption("Proyecto académico · Aplicaciones de Inteligencia Artificial · INACAP")


# ==========================================================================
# Pantallas 2, 3 y 5 · Consultar, resultado y encuesta
# ==========================================================================
def validar(pregunta: str) -> bool:
    if not pregunta.strip():
        st.warning("Escribe tu pregunta antes de enviar.")
        return False
    if len(pregunta.strip()) > config.MAX_CHARS_PREGUNTA:
        st.warning(f"Tu pregunta supera los {config.MAX_CHARS_PREGUNTA} caracteres. Acórtala un poco.")
        return False
    return True


def procesar_pendiente():
    """Responde la pregunta guardada en ss.en_proceso.

    La pregunta se guarda en la sesión ANTES de llamar a la IA. Si el usuario toca otro control
    mientras la IA piensa (por ejemplo el modo oscuro), Streamlit reinicia la página, pero la
    pregunta sigue guardada y se vuelve a procesar en vez de perderse.
    """
    pregunta, tema = ss.en_proceso["pregunta"], ss.en_proceso["tema"]
    with st.chat_message("user", avatar="🧑‍🎓"):
        st.markdown(f'<div class="tc-user">{html.escape(pregunta)}</div>', unsafe_allow_html=True)
    with st.chat_message("assistant", avatar="🎓"):
        st.markdown('<div class="tc-typing"><span></span><span></span><span></span>'
                    '<small>Buscando en el reglamento…</small></div>', unsafe_allow_html=True)
    try:
        r: Resultado = motor().responder(pregunta, tema)
    except Exception as e:  # Ollama caído, índice vacío, etc.
        ss.en_proceso = None
        ss.error = (f"No pude responder ahora ({type(e).__name__}). Intenta de nuevo en un momento.",
                    str(e)[:300])
        return
    meta = leer_meta_indice() or {}
    top = r.fuentes[0] if r.fuentes else None
    consulta_id = ss.en_proceso.get("consulta_id")  # evita registrar dos veces si hubo reinicio
    if consulta_id is None:
        consulta_id = db.registrar_consulta(
            tema, r.confianza, r.similitud, r.derivada, r.latencia_s, r.modelo,
            top.articulo if top and not r.derivada else None, meta.get("version"))
        ss.en_proceso["consulta_id"] = consulta_id
    ss.historial.append({"hora": datetime.now().strftime("%H:%M"), "tema": tema or "Sin tema",
                         "res": r, "consulta_id": consulta_id, "feedback": None,
                         "form": False})
    ss.en_proceso = None


def render_respuesta(i: int, item: dict):
    r: Resultado = item["res"]
    with st.chat_message("user", avatar="🧑‍🎓"):
        st.markdown(f'<div class="tc-user">{html.escape(r.pregunta)}</div>', unsafe_allow_html=True)
    with st.chat_message("assistant", avatar="🎓"):
        if r.derivada:
            texto = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", html.escape(r.respuesta))
            st.markdown(f'<div class="tc-aviso">🤔 {texto}</div>', unsafe_allow_html=True)
            st.markdown(chip("baja"), unsafe_allow_html=True)
        else:
            st.markdown(r.respuesta)
            if not r.fuentes:  # respuesta del sistema (p. ej. "¿qué reglamento usas?")
                st.markdown('<span class="tc-chip tc-alta">ℹ️ Información del sistema</span>',
                            unsafe_allow_html=True)
                render_feedback(i, item)
                return
            f = r.fuentes[0]
            st.markdown(f'<div class="tc-fuente">📄 <b>Fuente:</b> {f.cita()}</div>',
                        unsafe_allow_html=True)
            n_ok = sum(1 for x in r.fuentes if x.similitud >= config.UMBRAL_MINIMO)
            st.markdown(chip(r.confianza, f" · {n_ok} de {len(r.fuentes)} fragmentos "
                                          f"· sim. {r.similitud:.2f} · {r.latencia_s:.1f} s"),
                        unsafe_allow_html=True)
            with st.expander("Ver texto del artículo"):
                for x in r.fuentes:
                    st.markdown(f"**{x.cita()}** — similitud {x.similitud:.2f}")
                    st.caption(x.texto)
        render_feedback(i, item)


def render_feedback(i: int, item: dict):
    if item["feedback"] == "up":
        st.markdown('<div class="tc-ok">¡Gracias! Nos alegra que te haya servido. 👍</div>',
                    unsafe_allow_html=True)
        return
    if item["feedback"] == "down":
        st.markdown('<div class="tc-ok">✅ <b>¡Gracias!</b> Tu corrección llegó al equipo y se usará '
                    'para mejorar las respuestas.</div>', unsafe_allow_html=True)
        return
    with st.container(horizontal=True, vertical_alignment="center", gap="small", key=f"tc_fb{i}"):
        st.markdown("**¿Te sirvió?**", width="content")
        if st.button("👍", key=f"up{i}", width="content"):
            db.registrar_feedback(item["consulta_id"], True)
            item["feedback"] = "up"
            st.rerun()
        if st.button("👎", key=f"down{i}", width="content"):
            item["form"] = True
    if item["form"]:
        with st.form(f"form{i}"):
            st.markdown("#### 👎 ¿Qué estuvo mal en la respuesta?")
            motivo = st.radio("Motivo", config.MOTIVOS, key=f"motivo{i}", label_visibility="collapsed")
            comentario = st.text_area("Comentario adicional", max_chars=500, key=f"coment{i}")
            st.caption("No se guarda tu identidad: solo el motivo, el comentario y el tema. "
                       "Te recomendamos no escribir datos personales.")
            if st.form_submit_button("Enviar corrección", type="primary"):
                r: Resultado = item["res"]
                db.registrar_feedback(item["consulta_id"], False, motivo, comentario.strip(),
                                      r.pregunta, r.respuesta)
                item["feedback"] = "down"
                item["form"] = False
                st.rerun()


def pagina_consultar():
    header()
    ok, msg = estado_ollama()
    if config.LLM_PROVIDER == "ollama" and not ok:
        st.error(f"⚙️ {msg}")
    try:
        if motor().n_fragmentos() == 0:
            st.warning("El reglamento aún no está indexado. Entra al panel **Admin** y presiona "
                       "*Reindexar*, o ejecuta `python rag.py` con el PDF en `data/reglamento.pdf`.")
    except Exception as e:
        st.error(f"No pude abrir el índice: {e}")

    with st.chat_message("assistant", avatar="🎓"):
        st.markdown("Hola 👋 Escribe tu duda con tus palabras. Busco la respuesta en el Reglamento "
                    "Académico y te digo de qué artículo sale.")
    c1, c2 = st.columns([1, 2])
    tema = c1.selectbox("Tema (opcional)", ["(sin tema)"] + config.TEMAS)
    c2.caption("")
    c2.caption("Ejemplos: «¿Cómo justifico una inasistencia por enfermedad?» · "
               "«¿Cuántas veces puedo reprobar un mismo ramo?»")
    tema = None if tema == "(sin tema)" else tema

    for i, item in enumerate(ss.historial):
        render_respuesta(i, item)

    if ss.get("error"):  # error de la última consulta (se muestra una vez)
        msg, detalle = ss.pop("error")
        st.error(msg)
        st.caption(detalle)

    pregunta = st.chat_input("Escribe tu pregunta… (máx. 500 caracteres)",
                             max_chars=config.MAX_CHARS_PREGUNTA)
    if ss.pendiente and not pregunta:  # viene desde una pregunta frecuente del inicio
        pregunta, ss.pendiente = ss.pendiente, None
    if pregunta and validar(pregunta) and not ss.en_proceso:
        ss.en_proceso = {"pregunta": pregunta.strip(), "tema": tema}
    if ss.en_proceso:
        procesar_pendiente()
        st.rerun()


# ==========================================================================
# Pantalla 4 · Historial (solo en la sesión del navegador)
# ==========================================================================
def historial_txt() -> str:
    lineas = ["TrabajandoChicos · Historial de la sesión",
              f"Exportado: {datetime.now():%d-%m-%Y %H:%M}", "=" * 50]
    for it in ss.historial:
        r = it["res"]
        lineas += [f"[{it['hora']}] Tema: {it['tema']}", f"Pregunta: {r.pregunta}",
                   f"Respuesta: {r.respuesta}"]
        if not r.derivada and r.fuentes:
            lineas.append(f"Fuente: {r.fuentes[0].cita()} · Confianza {r.confianza}")
        lineas.append("-" * 50)
    lineas.append("Las respuestas son orientativas. Confirma en Asuntos Estudiantiles.")
    return "\n".join(lineas)


def pagina_historial():
    header()
    izq, der = st.columns([1, 2.4])
    with izq:
        st.markdown("**Historial de esta sesión**")
        if not ss.historial:
            st.caption("Aún no haces preguntas.")
        opciones = list(range(len(ss.historial)))
        sel = st.radio("Consultas", opciones, index=len(opciones) - 1 if opciones else None,
                       format_func=lambda i: f"{ss.historial[i]['hora']} · "
                                             f"{ss.historial[i]['res'].pregunta[:60]}",
                       label_visibility="collapsed") if opciones else None
        st.download_button("⬇ Descargar (.txt)", historial_txt(), file_name="historial_trabajandochicos.txt",
                           disabled=not ss.historial, use_container_width=True)
        if st.button("🗑 Borrar historial", use_container_width=True, disabled=not ss.historial):
            ss.historial = []
            st.rerun()
    with der:
        if sel is not None:
            it = ss.historial[sel]
            st.caption(f"{it['hora']} · {it['tema']}")
            render_respuesta(sel, it)
        st.markdown('<div class="tc-aviso">ℹ️ El historial vive solo en la memoria de tu navegador '
                    'mientras la pestaña está abierta. Al cerrarla se borra. Si quieres conservarlo, '
                    'descárgalo como .txt.</div>', unsafe_allow_html=True)


# ==========================================================================
# Pantallas 6 y 7 · Login y panel de administración
# ==========================================================================
def login():
    _, centro, _ = st.columns([1, 1.3, 1])
    with centro, st.form("login"):
        st.markdown("### 🔐 Acceso administrador")
        clave = st.text_input("Clave", type="password")
        if st.form_submit_button("Ingresar", type="primary", use_container_width=True):
            if clave == config.ADMIN_PASSWORD:
                ss.admin = True
                st.rerun()
            st.error("Clave incorrecta. Acceso denegado.")


def tarjeta(col, titulo, valor, pie, ok: bool | None):
    clase = "ok" if ok else ("bad" if ok is False else "")
    col.markdown(f"<div class='tc-card tc-kpi'><div class='tit'>{titulo}</div>"
                 f"<div class='val {clase}'>{valor}</div><div class='pie'>{pie}</div></div>",
                 unsafe_allow_html=True)


def pagina_admin():
    header()
    if not ss.admin:
        login()
        return
    c1, c2 = st.columns([4, 1])
    dias = c1.selectbox("Periodo", [7, 30, 365], format_func=lambda d: f"Últimos {d} días")
    if c2.button("Salir", use_container_width=True):
        ss.admin = False
        st.rerun()
    desde = datetime.now() - timedelta(days=dias)
    st.markdown(f"## Panel de administración · {desde:%d-%m} al {datetime.now():%d-%m-%Y}")

    m = db.metricas(dias)
    k = st.columns(4)
    pu, sr, tm = m["pct_utiles"], m["pct_sin_respuesta"], m["tiempo_medio_s"]
    tarjeta(k[0], "Respuestas útiles", f"{pu:.0f} %" if pu is not None else "—",
            f"meta ≥ 80 % · {m['votos']} votos", None if pu is None else pu >= 80)
    tarjeta(k[1], "Sin respuesta", f"{sr:.0f} %" if sr is not None else "—", "confianza baja", None)
    tarjeta(k[2], "Tiempo medio", f"{tm:.1f} s" if tm is not None else "—", "meta ≤ 10 s",
            None if tm is None else tm <= 10)
    tarjeta(k[3], "Consultas", m["consultas"], "en el periodo", None)
    st.write("")

    izq, der = st.columns(2)
    with izq:
        st.markdown("#### Temas más consultados")
        if m["temas"].empty:
            st.caption("Sin consultas en el periodo.")
        barras = "".join(
            f'<div class="tc-bar"><span class="lab">{html.escape(str(t))}</span><div class="track">'
            f'<div class="fill" style="width:{pct:.0f}%"></div></div><span class="pct">{pct:.0f} %</span></div>'
            for t, pct in m["temas"].items())
        if barras:
            st.markdown(f'<div class="tc-card">{barras}</div>', unsafe_allow_html=True)
    with der:
        fb = db.feedback_df()
        pend = fb[fb["estado"] == "pendiente"] if not fb.empty else fb
        st.markdown(f"#### Correcciones pendientes de revisión ({len(pend)})")
        if pend.empty:
            st.caption("No hay correcciones pendientes. 🎉")
        else:
            idx = st.radio("Corrección", pend.index,
                           format_func=lambda j: f"{pend.loc[j, 'ts'][:10]} · {pend.loc[j, 'tema'] or 'Sin tema'}"
                                                 f" · {pend.loc[j, 'motivo']}",
                           label_visibility="collapsed")
            fila = pend.loc[idx]
            b1, b2 = st.columns(2)
            if b1.button("Marcar como resuelta", use_container_width=True):
                db.cambiar_estado_feedback(int(fila["id"]), "resuelta")
                st.rerun()
            if b2.button("Agregar al set de prueba", type="primary", use_container_width=True):
                agregar_a_set(fila)
                db.cambiar_estado_feedback(int(fila["id"]), "en_set_prueba")
                st.rerun()
    if not fb.empty and not pend.empty:
        st.markdown("#### Detalle del caso seleccionado")
        st.markdown(f"**Pregunta:** «{fila['pregunta']}» · Confianza: {fila['confianza']} "
                    f"({fila['similitud']:.2f})")
        st.markdown(f"**Respuesta entregada:** {fila['respuesta']}")
        st.caption(f"Comentario: «{fila['comentario'] or '—'}»")

    st.divider()
    render_evaluacion()
    st.divider()
    a, b = st.columns(2)
    with a:
        st.markdown("#### ⬇ Exportar métricas (Excel)")
        st.caption("Un archivo .xlsx con las hojas Resumen, Consultas, Encuestas y Evaluación.")
        ruta_eval = config.EVAL_DIR / "metricas.json"
        m_eval = json.loads(ruta_eval.read_text(encoding="utf-8")) if ruta_eval.exists() else None
        st.download_button(
            "⬇ Descargar métricas (.xlsx)", db.exportar_excel(dias, m_eval),
            f"metricas_trabajandochicos_{datetime.now():%Y%m%d}.xlsx",
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", type="primary")
    with b:
        st.markdown("#### 🔄 Reindexar reglamento")
        meta = leer_meta_indice()
        if meta:
            st.caption(f"En uso: **{meta.get('reglamento', '—')} {meta.get('vigencia', '')}** · "
                       f"índice {meta['version']} · {meta['pdf']} · "
                       f"{meta['fragmentos']} fragmentos · {meta['articulos']} artículos · "
                       f"sha256 {meta['pdf_sha256'][:10]}…")
        else:
            st.caption("Todavía no hay índice.")
        nuevo = st.file_uploader("Subir nueva versión del PDF (opcional)", type="pdf")
        n1, n2 = st.columns([1.4, 1])
        nombre = n1.text_input("Nombre del reglamento", value=(meta or {}).get("reglamento", ""),
                               placeholder="Reglamento Académico INACAP")
        vigencia = n2.text_input("Año / versión", value=(meta or {}).get("vigencia", ""),
                                 placeholder="2025")
        if st.button("Reindexar", type="primary"):
            if nuevo is not None:
                config.DATA_DIR.mkdir(parents=True, exist_ok=True)
                config.PDF_PATH.write_bytes(nuevo.getvalue())
            if not config.PDF_PATH.exists():
                st.error(f"No encuentro el PDF en {config.PDF_PATH}.")
            else:
                with st.spinner("Indexando (puede tardar 1-2 minutos)…"):
                    try:
                        meta = motor().indexar(config.PDF_PATH, nombre.strip(), vigencia.strip())
                        st.markdown(f'<div class="tc-ok">✅ Listo: {meta["reglamento"]} {meta["vigencia"]} · '
                                    f'índice {meta["version"]} con {meta["fragmentos"]} fragmentos.</div>',
                                    unsafe_allow_html=True)
                    except Exception as e:
                        st.error(f"Error al indexar: {e}")


def agregar_a_set(fila):
    """Guarda la pregunta corregida en eval/pendientes_set.csv para completar su respuesta esperada."""
    ruta = config.EVAL_DIR / "pendientes_set.csv"
    nueva = pd.DataFrame([{"pregunta": fila["pregunta"], "tema": fila["tema"] or "",
                           "motivo": fila["motivo"], "comentario": fila["comentario"] or "",
                           "articulo_esperado": "", "palabras_clave": ""}])
    nueva.to_csv(ruta, mode="a", header=not ruta.exists(), index=False, encoding="utf-8")


def render_evaluacion():
    st.markdown("#### 🧪 Última evaluación del modelo (set de prueba)")
    ruta = config.EVAL_DIR / "metricas.json"
    if not ruta.exists():
        st.caption("Aún no se corre la evaluación. Ejecuta `python evaluate.py`.")
        return
    m = json.loads(ruta.read_text(encoding="utf-8"))
    c = st.columns(5)
    c[0].metric("Aciertos", f"{m['pct_aciertos']:.0f} %", help="Meta EV3: ≥ 85 %")
    c[1].metric("Recall@4", f"{m['recall_top4']:.0f} %")
    c[2].metric("Derivación OK", f"{m['pct_derivacion_correcta']:.0f} %")
    c[3].metric("Latencia", f"{m['latencia_media_s']:.1f} s")
    c[4].metric("Casos", m["casos"])
    st.caption(f"Fecha {m['fecha']} · modelo {m['modelo']} · índice {m['version_indice']}")


# ==========================================================================
PAG_INICIO = st.Page(pagina_inicio, title="Inicio", icon="🏠", default=True)
PAG_CONSULTAR = st.Page(pagina_consultar, title="Consultar", icon="💬", url_path="consultar")
PAG_HISTORIAL = st.Page(pagina_historial, title="Historial", icon="🕘", url_path="historial")
PAG_ADMIN = st.Page(pagina_admin, title="Admin", icon="🔐", url_path="admin")
st.navigation([PAG_INICIO, PAG_CONSULTAR, PAG_HISTORIAL, PAG_ADMIN], position="top").run()
