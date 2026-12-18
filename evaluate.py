"""Evaluación del modelo sobre el set de prueba (eval/preguntas_eval.csv).

Uso:  python evaluate.py            (usa Ollama, como la app)
      python evaluate.py --sugerir   (ayuda a completar el set: muestra artículos candidatos)
      python evaluate.py --solo-recuperacion   (no llama al LLM: mide solo la búsqueda, rápido)
      python evaluate.py --calibrar  (prueba umbrales de 0,40 a 0,80 y recomienda UMBRAL_MINIMO)

Columnas del CSV:
  id, pregunta, tema, articulo_esperado, palabras_clave
  - articulo_esperado: número(s) de artículo que contienen la respuesta, separados por "|".
    Escribe NO_APLICA si la pregunta está fuera del reglamento (lo correcto es derivar).
  - palabras_clave: términos que debe contener una respuesta correcta, separados por ";".
    Basta con que aparezca la mitad (redondeado hacia arriba).

Un caso es CORRECTO si:
  - articulo_esperado = NO_APLICA  -> el sistema derivó (confianza baja), o
  - en otro caso -> no derivó, uno de los artículos esperados está en el top-4 recuperado
    y la respuesta contiene las palabras clave mínimas.

Salidas: eval/resultados_<fecha>.csv (detalle por caso) y eval/metricas.json (resumen que
muestra el panel Admin).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import unicodedata
from datetime import datetime

import pandas as pd

import config
from rag import MotorRAG, leer_meta_indice


def normalizar(t: str) -> str:
    t = unicodedata.normalize("NFD", str(t).lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"(\d),(\d)", r"\1.\2", t)  # "4,0" y "4.0" cuentan igual


def evaluar(solo_recuperacion: bool = False) -> dict:
    casos = pd.read_csv(config.EVAL_DIR / "preguntas_eval.csv", dtype=str).fillna("")
    casos = casos[casos["articulo_esperado"].str.strip() != ""]
    if casos.empty:
        raise SystemExit("El set no tiene 'articulo_esperado' completado. Complétalo primero.")
    motor = MotorRAG()
    filas = []
    for _, c in casos.iterrows():
        esperado = [a.strip() for a in c["articulo_esperado"].split("|") if a.strip()]
        fuera = esperado == ["NO_APLICA"]
        tema = c.get("tema") or None
        if solo_recuperacion:
            fuentes = motor.recuperar(c["pregunta"], tema)
            sim = fuentes[0].similitud if fuentes else 0
            derivada = sim < config.UMBRAL_MINIMO
            respuesta, lat, respuesta_llm = "", 0.0, ""
        else:
            r = motor.responder(c["pregunta"], tema)
            fuentes, sim, derivada, respuesta, lat = r.fuentes, r.similitud, r.derivada, r.respuesta, r.latencia_s
            respuesta_llm = r.respuesta_llm
        recuperados = [f.articulo for f in fuentes]
        en_top = any(a in recuperados for a in esperado)
        claves = [normalizar(k.strip()) for k in c["palabras_clave"].split(";") if k.strip()]
        minimo = math.ceil(len(claves) / 2)
        hallados = sum(1 for k in claves if k in normalizar(respuesta))
        if fuera:
            correcto = derivada
        elif solo_recuperacion:
            correcto = (not derivada) and en_top
        else:
            correcto = (not derivada) and en_top and hallados >= minimo
        filas.append({
            "id": c["id"], "pregunta": c["pregunta"], "esperado": "|".join(esperado),
            "recuperados": "|".join(recuperados), "similitud": sim, "derivada": derivada,
            "articulo_en_top4": en_top if not fuera else "",
            "claves_halladas": f"{hallados}/{len(claves)}" if not fuera else "",
            "correcto": correcto, "latencia_s": lat, "respuesta": respuesta,
            "respuesta_llm_original": respuesta_llm,
        })
        print(f"[{'OK' if correcto else 'X '}] {c['id']:>3} sim={sim:.2f} {c['pregunta'][:60]}")

    df = pd.DataFrame(filas)
    dentro = df[df["esperado"] != "NO_APLICA"]
    fuera_df = df[df["esperado"] == "NO_APLICA"]
    no_der = df[~df["derivada"].astype(bool)]
    meta = leer_meta_indice() or {}
    metricas = {
        "fecha": datetime.now().isoformat(timespec="seconds"),
        "modelo": "solo-recuperacion" if solo_recuperacion else f"{config.LLM_PROVIDER}:{config.LLM_MODEL}",
        "embed_model": config.EMBED_MODEL,
        "version_indice": meta.get("version", "?"),
        "umbral_minimo": config.UMBRAL_MINIMO,
        "casos": len(df),
        "pct_aciertos": round(100 * df["correcto"].mean(), 1),
        "recall_top4": round(100 * dentro["articulo_en_top4"].astype(bool).mean(), 1) if len(dentro) else 0,
        "pct_derivacion_correcta": round(100 * fuera_df["derivada"].astype(bool).mean(), 1) if len(fuera_df) else 0,
        "falsos_rechazos": int(dentro["derivada"].astype(bool).sum()),   # derivó y sí había respuesta
        "falsos_positivos": int((~fuera_df["derivada"].astype(bool)).sum()),  # respondió fuera del reglamento
        "latencia_media_s": round(no_der["latencia_s"].mean(), 2) if len(no_der) else 0,
        "latencia_p95_s": round(no_der["latencia_s"].quantile(.95), 2) if len(no_der) else 0,
    }
    sello = datetime.now().strftime("%Y%m%d-%H%M")
    df.to_csv(config.EVAL_DIR / f"resultados_{sello}.csv", index=False, encoding="utf-8-sig")
    (config.EVAL_DIR / "metricas.json").write_text(json.dumps(metricas, ensure_ascii=False, indent=2),
                                                   encoding="utf-8")
    print(json.dumps(metricas, ensure_ascii=False, indent=2))
    return metricas


def sugerir():
    """Muestra, para cada pregunta del set, los artículos recuperados y su texto, para ayudar
    a completar a mano 'articulo_esperado' y 'palabras_clave' (hay que verificarlos leyendo el PDF)."""
    casos = pd.read_csv(config.EVAL_DIR / "preguntas_eval.csv", dtype=str).fillna("")
    motor = MotorRAG()
    filas = []
    for _, c in casos.iterrows():
        fuentes = motor.recuperar(c["pregunta"], c.get("tema") or None)
        filas.append({"id": c["id"], "pregunta": c["pregunta"],
                      "sugeridos": " | ".join(f"art {f.articulo} ({f.similitud:.2f})" for f in fuentes),
                      "texto_top1": fuentes[0].texto[:400] if fuentes else ""})
        print(f"{c['id']:>3} {c['pregunta'][:55]:<55} -> {filas[-1]['sugeridos']}")
    ruta = config.EVAL_DIR / "sugerencias_set.csv"
    pd.DataFrame(filas).to_csv(ruta, index=False, encoding="utf-8-sig")
    print(f"\nGuardado en {ruta}. Revisa el PDF y completa eval/preguntas_eval.csv.")


def calibrar():
    """Busca el UMBRAL_MINIMO que más aciertos da sin llamar al LLM (rápido).

    Para cada umbral candidato: una pregunta del reglamento es correcta si su similitud supera
    el umbral y el artículo esperado está en el top-4; una pregunta fuera del reglamento es
    correcta si queda bajo el umbral (se deriva). Ante empate gana el umbral con menos
    falsos positivos y, después, el más bajo (pierde menos respuestas válidas)."""
    casos = pd.read_csv(config.EVAL_DIR / "preguntas_eval.csv", dtype=str).fillna("")
    casos = casos[casos["articulo_esperado"].str.strip() != ""]
    motor = MotorRAG()
    datos = []
    for _, c in casos.iterrows():
        esperado = [a.strip() for a in c["articulo_esperado"].split("|") if a.strip()]
        fuentes = motor.recuperar(c["pregunta"], c.get("tema") or None)
        sim = fuentes[0].similitud if fuentes else 0.0
        fuera = esperado == ["NO_APLICA"]
        en_top = any(f.articulo in esperado for f in fuentes)
        datos.append((c["id"], sim, fuera, en_top))
        print(f"{c['id']:>3} sim={sim:.3f} {'FUERA ' if fuera else ('top4 OK' if en_top else 'top4 X ')} "
              f"{c['pregunta'][:55]}")
    filas = []
    for u in [x / 100 for x in range(40, 81)]:
        fp = sum(1 for _, s, f, _t in datos if f and s >= u)
        fr = sum(1 for _, s, f, _t in datos if not f and s < u)
        ok = sum(1 for _, s, f, t in datos if (f and s < u) or (not f and s >= u and t))
        filas.append({"umbral": u, "aciertos": ok, "pct_aciertos": round(100 * ok / len(datos), 1),
                      "falsos_positivos": fp, "falsos_rechazos": fr})
    df = pd.DataFrame(filas)
    mejor = df.sort_values(["aciertos", "falsos_positivos", "umbral"],
                           ascending=[False, True, True]).iloc[0]
    df.to_csv(config.EVAL_DIR / "calibracion.csv", index=False, encoding="utf-8-sig")
    print("\n" + df.to_string(index=False))
    print(f"\nRecomendado: UMBRAL_MINIMO={mejor['umbral']:.2f} -> {int(mejor['aciertos'])}/{len(datos)} "
          f"aciertos de recuperación, {int(mejor['falsos_positivos'])} falsos positivos, "
          f"{int(mejor['falsos_rechazos'])} falsos rechazos.")
    print("Escríbelo en el archivo .env (UMBRAL_MINIMO=...) y vuelve a correr: python evaluate.py")
    print("Nota: aunque una pregunta fuera del reglamento supere el umbral, si el LLM responde "
          "'No encontré...' el sistema igual la deriva.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--solo-recuperacion", action="store_true",
                   help="mide solo la búsqueda, sin llamar al LLM")
    p.add_argument("--sugerir", action="store_true",
                   help="propone artículos para completar el set de prueba")
    p.add_argument("--calibrar", action="store_true",
                   help="prueba varios umbrales de similitud y recomienda UMBRAL_MINIMO")
    a = p.parse_args()
    if a.calibrar:
        calibrar()
    elif a.sugerir:
        sugerir()
    else:
        evaluar(a.solo_recuperacion)
