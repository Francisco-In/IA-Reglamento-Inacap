"""Persistencia en SQLite (archivo data/trabajandochicos.db).

Por diseño (EV3) NO se guardan conversaciones ni datos personales:
- `consultas`: un registro anónimo por consulta (tema, confianza, similitud, latencia, modelo,
  versión del índice). Sin el texto de la pregunta.
- `feedback`: la valoración 👍/👎. Solo cuando el estudiante envía una corrección (👎) se
  guarda la pregunta y la respuesta, para que el equipo pueda revisarla y sumarla al set de prueba.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta

import pandas as pd

import config

ESQUEMA = """
CREATE TABLE IF NOT EXISTS consultas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    tema TEXT,
    confianza TEXT NOT NULL,
    similitud REAL NOT NULL,
    derivada INTEGER NOT NULL,
    latencia_s REAL NOT NULL,
    modelo TEXT,
    articulo TEXT,
    version_indice TEXT
);
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    consulta_id INTEGER REFERENCES consultas(id),
    util INTEGER NOT NULL,
    motivo TEXT,
    comentario TEXT,
    pregunta TEXT,
    respuesta TEXT,
    estado TEXT NOT NULL DEFAULT 'pendiente'
);
"""


@contextmanager
def conexion():
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(config.DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    finally:
        con.close()


def init():
    with conexion() as con:
        con.executescript(ESQUEMA)


def ahora() -> str:
    return datetime.now().isoformat(timespec="seconds")


def registrar_consulta(tema, confianza, similitud, derivada, latencia_s, modelo, articulo,
                       version_indice) -> int:
    with conexion() as con:
        cur = con.execute(
            "INSERT INTO consultas (ts, tema, confianza, similitud, derivada, latencia_s, modelo,"
            " articulo, version_indice) VALUES (?,?,?,?,?,?,?,?,?)",
            (ahora(), tema, confianza, similitud, int(derivada), latencia_s, modelo, articulo,
             version_indice))
        return cur.lastrowid


def registrar_feedback(consulta_id, util: bool, motivo=None, comentario=None, pregunta=None,
                       respuesta=None):
    with conexion() as con:
        con.execute(
            "INSERT INTO feedback (ts, consulta_id, util, motivo, comentario, pregunta, respuesta,"
            " estado) VALUES (?,?,?,?,?,?,?,?)",
            (ahora(), consulta_id, int(util), motivo, comentario, pregunta, respuesta,
             "ok" if util else "pendiente"))


def cambiar_estado_feedback(feedback_id: int, estado: str):
    with conexion() as con:
        con.execute("UPDATE feedback SET estado=? WHERE id=?", (estado, feedback_id))


def consultas_df(desde: datetime | None = None) -> pd.DataFrame:
    with conexion() as con:
        df = pd.read_sql_query("SELECT * FROM consultas ORDER BY ts", con)
    if desde is not None and not df.empty:
        df = df[pd.to_datetime(df["ts"]) >= desde]
    return df


def feedback_df(desde: datetime | None = None) -> pd.DataFrame:
    with conexion() as con:
        df = pd.read_sql_query(
            "SELECT f.*, c.tema, c.confianza, c.similitud FROM feedback f "
            "LEFT JOIN consultas c ON c.id = f.consulta_id ORDER BY f.ts DESC", con)
    if desde is not None and not df.empty:
        df = df[pd.to_datetime(df["ts"]) >= desde]
    return df


def metricas(dias: int = 7) -> dict:
    desde = datetime.now() - timedelta(days=dias)
    c = consultas_df(desde)
    f = feedback_df(desde)
    total = len(c)
    votos = len(f)
    return {
        "consultas": total,
        "pct_utiles": round(100 * f["util"].mean(), 1) if votos else None,
        "votos": votos,
        "pct_sin_respuesta": round(100 * c["derivada"].mean(), 1) if total else None,
        "tiempo_medio_s": round(c.loc[c["derivada"] == 0, "latencia_s"].mean(), 1)
        if total and (c["derivada"] == 0).any() else None,
        "temas": (c["tema"].fillna("Otros").value_counts(normalize=True) * 100).round(0)
        if total else pd.Series(dtype=float),
    }


def exportar_excel(dias: int, metricas_eval: dict | None = None) -> bytes:
    """Arma un .xlsx con hojas Resumen, Consultas, Encuestas y Evaluación (una columna por dato)."""
    import io

    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    desde = datetime.now() - timedelta(days=dias)
    m = metricas(dias)
    resumen = pd.DataFrame([
        ("Periodo", f"{desde:%d-%m-%Y} al {datetime.now():%d-%m-%Y}", ""),
        ("Consultas", m["consultas"], ""),
        ("Respuestas útiles (%)", m["pct_utiles"], "≥ 80 %"),
        ("Votos de la encuesta", m["votos"], ""),
        ("Sin respuesta / derivadas (%)", m["pct_sin_respuesta"], ""),
        ("Tiempo medio de respuesta (s)", m["tiempo_medio_s"], "≤ 10 s"),
    ] + [(f"Tema: {t}", f"{p:.0f} %", "") for t, p in m["temas"].items()],
        columns=["Métrica", "Valor", "Meta"])
    hojas = {
        "Resumen": resumen,
        "Consultas": consultas_df(desde).rename(columns={
            "ts": "fecha_hora", "latencia_s": "latencia (s)", "version_indice": "versión índice"}),
        "Encuestas": feedback_df(desde).rename(columns={"ts": "fecha_hora"}),
    }
    if metricas_eval:
        hojas["Evaluación"] = pd.DataFrame(list(metricas_eval.items()), columns=["Métrica", "Valor"])

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        for nombre, df in hojas.items():
            df.to_excel(xw, sheet_name=nombre, index=False)
            ws = xw.sheets[nombre]
            for celda in ws[1]:
                celda.font = Font(bold=True, color="FFFFFF")
                celda.fill = PatternFill("solid", fgColor="ED1C24")
                celda.alignment = Alignment(vertical="center")
            for i, col in enumerate(df.columns, start=1):
                largo = max([len(str(col))] + [len(str(v)) for v in df[col].head(200)])
                ws.column_dimensions[get_column_letter(i)].width = min(max(10, largo + 2), 60)
            ws.freeze_panes = "A2"
    return buf.getvalue()
