"""Motor RAG de TrabajandoChicos.

Flujo: PDF del reglamento -> fragmentos por artículo (~800 caracteres) -> vectores bge-m3
-> ChromaDB. Para cada pregunta: se recuperan los 4 fragmentos más parecidos; si la mejor
similitud es < 0,55 NO se llama al LLM y se deriva a Asuntos Estudiantiles; si no, el LLM
(Llama 3.1 8B en Ollama) redacta la respuesta usando solo esos fragmentos.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

import config

INDEX_META = config.CHROMA_DIR / "index_meta.json"

RE_ARTICULO = re.compile(r"(?im)^\s*art[íi]culo\s+(\d+)\s*[°ºo]?\s*[.:\-–]?")
RE_SECCION = re.compile(r"(?im)^\s*((?:t[íi]tulo|cap[íi]tulo|p[áa]rrafo)\s+[ivxlcdm\d]+[^\n]*)$")

SYSTEM_PROMPT = """Eres TrabajandoChicos, un asistente que responde dudas de estudiantes sobre el \
Reglamento Académico de INACAP.
Reglas:
1. Responde SOLO con la información del CONTEXTO. Si el contexto no contiene la respuesta, \
di exactamente: "No encontré esta información en el reglamento." y no inventes.
2. Usa lenguaje simple, en español de Chile, en máximo 5 oraciones. Puedes usar **negritas** para el dato clave.
3. Menciona el número de artículo en el que te basas (por ejemplo: "según el artículo 24").
4. No des consejos fuera del reglamento ni pidas datos personales."""

# Si el LLM empieza su respuesta así, no encontró la información en los fragmentos.
RE_SIN_RESPUESTA = re.compile(r"(?i)\bno (encontr[ée]|se encuentra|hay informaci[óo]n|tengo informaci[óo]n)")
# ...salvo que igual cite un artículo ("No encontré el dato exacto, pero según el artículo 62...").
RE_CITA = re.compile(r"(?i)\bart[íi]culos?\s+\d+")


def MENSAJE_DERIVACION() -> str:
    return ("No encontré esta información en el Reglamento Académico cargado. "
            "Puede que tu duda dependa de tu sede o carrera. "
            f"**Te recomiendo consultar en {config.CONTACTO_DERIVACION}.**")


USER_PROMPT = """CONTEXTO (fragmentos del reglamento):
{contexto}

PREGUNTA DEL ESTUDIANTE: {pregunta}

Respuesta:"""


# --------------------------------------------------------------------------
# Indexación
# --------------------------------------------------------------------------
def _leer_pdf(pdf_path: Path) -> tuple[str, list[int]]:
    """Devuelve el texto completo y, para cada página, el offset donde empieza."""
    reader = PdfReader(str(pdf_path))
    partes, offsets, pos = [], [], 0
    for page in reader.pages:
        texto = (page.extract_text() or "").replace("\r", "")
        offsets.append(pos)
        partes.append(texto + "\n")
        pos += len(texto) + 1
    return "".join(partes), offsets


def _pagina_de(offset: int, offsets: list[int]) -> int:
    pagina = 1
    for i, inicio in enumerate(offsets):
        if inicio <= offset:
            pagina = i + 1
        else:
            break
    return pagina


def fragmentar(pdf_path: Path) -> list[Document]:
    """Corta el reglamento por artículo y subdivide los artículos largos (~800 caracteres)."""
    texto, offsets = _leer_pdf(pdf_path)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=config.CHUNK_SIZE, chunk_overlap=config.CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    secciones = [(m.start(), " ".join(m.group(1).split())) for m in RE_SECCION.finditer(texto)]
    articulos = list(RE_ARTICULO.finditer(texto))
    documento = pdf_path.stem.replace("_", " ")
    docs: list[Document] = []

    if not articulos:  # PDF sin "Artículo N": fragmentación simple por tamaño
        for i, trozo in enumerate(splitter.split_text(texto)):
            pos = texto.find(trozo[:50])
            docs.append(Document(page_content=trozo, metadata={
                "documento": documento, "articulo": "", "capitulo": "",
                "pagina": _pagina_de(max(pos, 0), offsets), "chunk": i}))
        return docs

    for idx, m in enumerate(articulos):
        inicio = m.start()
        fin = articulos[idx + 1].start() if idx + 1 < len(articulos) else len(texto)
        cuerpo = texto[inicio:fin].strip()
        # Si el artículo termina con el encabezado de la sección siguiente, se lo quitamos.
        sig = [s for s in secciones if inicio < s[0] < fin]
        if sig:
            cuerpo = texto[inicio:sig[0][0]].strip()
        capitulo = next((nombre for pos, nombre in reversed(secciones) if pos < inicio), "")
        num = m.group(1)
        trozos = splitter.split_text(cuerpo) if len(cuerpo) > config.CHUNK_SIZE else [cuerpo]
        for j, trozo in enumerate(trozos):
            encabezado = f"Artículo {num}" + (f" ({capitulo})" if capitulo else "")
            contenido = trozo if j == 0 else f"{encabezado} (continuación): {trozo}"
            docs.append(Document(page_content=contenido, metadata={
                "documento": documento, "articulo": num, "capitulo": capitulo,
                "pagina": _pagina_de(inicio, offsets), "chunk": j}))
    return docs


def detectar_reglamento(pdf_path: Path) -> tuple[str, str]:
    """Intenta leer el título y el año del reglamento desde las 2 primeras páginas del PDF."""
    try:
        reader = PdfReader(str(pdf_path))
        texto = "\n".join((p.extract_text() or "") for p in reader.pages[:2])
    except Exception:
        return "", ""
    titulo = ""
    for linea in texto.splitlines():
        if re.match(r"(?i)\s*reglamento\b", linea) and len(linea.strip()) < 120:
            titulo = " ".join(linea.split()).title().replace("Inacap", "INACAP")
            titulo = re.sub(r"[\s,\-–]*\b(19|20)\d\d\b\s*$", "", titulo)
            break
    anios = re.findall(r"\b(19[89]\d|20[0-4]\d)\b", texto)
    anio = max(set(anios), key=anios.count) if anios else ""
    return titulo, anio


RE_META = re.compile(
    r"(qu[ée]|cu[áa]l)\s+(es\s+el\s+|)reglamento|"
    r"(versi[óo]n|a[ñn]o|edici[óo]n|vigencia|fecha)\s+(es\s+|tiene\s+|)(del|de\s+este|de\s+tu)\s+reglamento|"
    r"reglamento\s+(est[áa]s|est[áa]n|)\s*(usando|ocupando|utilizando|consultando|cargado|vigente)|"
    r"de\s+qu[ée]\s+a[ñn]o\s+es\s+(el|este|tu)\s+reglamento", re.IGNORECASE)


def es_pregunta_sobre_reglamento(pregunta: str) -> bool:
    """Detecta preguntas sobre la base de conocimiento ("¿qué reglamento usas?")."""
    return bool(RE_META.search(pregunta))


def describir_reglamento() -> str:
    meta = leer_meta_indice()
    if not meta:
        return "Todavía no hay un reglamento cargado. Un administrador debe indexarlo desde el panel Admin."
    nombre = meta.get("reglamento") or "Reglamento Académico INACAP"
    vigencia = meta.get("vigencia")
    fecha = meta.get("fecha", "")[:10]
    if fecha:
        fecha = "-".join(reversed(fecha.split("-")))
    partes = [f"Estoy respondiendo con el **{nombre}**"]
    partes.append(f", versión **{vigencia}**." if vigencia else ".")
    partes.append(f"\n\nSe cargó el {fecha} desde el archivo *{meta.get('pdf', '')}* "
                  f"({meta.get('articulos', '?')} artículos, índice {meta.get('version', '')}).")
    partes.append(" Si tu duda depende de una versión anterior del reglamento, confirma en "
                  f"{config.CONTACTO_DERIVACION}.")
    return "".join(partes)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def leer_meta_indice() -> dict | None:
    if INDEX_META.exists():
        return json.loads(INDEX_META.read_text(encoding="utf-8"))
    return None


# --------------------------------------------------------------------------
# Motor
# --------------------------------------------------------------------------
@dataclass
class Fuente:
    documento: str
    articulo: str
    capitulo: str
    pagina: int
    texto: str
    similitud: float

    def cita(self) -> str:
        partes = [self.documento]
        if self.capitulo:
            partes.append(self.capitulo)
        if self.articulo:
            partes.append(f"art. {self.articulo}")
        partes.append(f"pág. {self.pagina}")
        return " · ".join(partes)


@dataclass
class Resultado:
    pregunta: str
    respuesta: str
    confianza: str            # "alta" | "media" | "baja"
    similitud: float          # mejor similitud del top-k
    derivada: bool            # True = se derivó a Asuntos Estudiantiles (similitud baja o el LLM no encontró la respuesta)
    latencia_s: float
    modelo: str
    fuentes: list[Fuente] = field(default_factory=list)
    respuesta_llm: str = ""   # texto original del LLM cuando se reemplazó por la derivación


def nivel_confianza(similitud: float) -> str:
    if similitud >= config.UMBRAL_ALTO:
        return "alta"
    if similitud >= config.UMBRAL_MINIMO:
        return "media"
    return "baja"


class MotorRAG:
    def __init__(self, embeddings=None, llm=None):
        from langchain_chroma import Chroma

        if embeddings is None:
            from langchain_ollama import OllamaEmbeddings
            embeddings = OllamaEmbeddings(model=config.EMBED_MODEL, base_url=config.OLLAMA_BASE_URL)
        self.embeddings = embeddings
        self._llm = llm
        self.store = Chroma(
            collection_name=config.COLLECTION,
            embedding_function=embeddings,
            persist_directory=str(config.CHROMA_DIR),
            collection_metadata={"hnsw:space": "cosine"},
        )

    # ---- índice ---------------------------------------------------------
    def n_fragmentos(self) -> int:
        return self.store._collection.count()

    def indexar(self, pdf_path: Path = config.PDF_PATH, nombre: str = "", vigencia: str = "") -> dict:
        """(Re)construye el índice completo a partir del PDF y guarda su versión."""
        docs = fragmentar(pdf_path)
        if not docs:
            raise ValueError("El PDF no tiene texto extraíble (¿es un escaneo?).")
        existentes = self.store.get(include=[])["ids"]
        if existentes:
            self.store.delete(ids=existentes)
        ids = [f"{d.metadata['articulo'] or 'x'}-{d.metadata['chunk']}-{i}" for i, d in enumerate(docs)]
        for i in range(0, len(docs), 64):
            self.store.add_documents(docs[i:i + 64], ids=ids[i:i + 64])
        titulo_pdf, anio_pdf = detectar_reglamento(pdf_path)
        meta = {
            "reglamento": nombre or config.REGLAMENTO_NOMBRE or titulo_pdf or "Reglamento Académico INACAP",
            "vigencia": vigencia or config.REGLAMENTO_VIGENCIA or anio_pdf,
            "version": datetime.now().strftime("v%Y%m%d-%H%M%S"),
            "pdf": pdf_path.name,
            "pdf_sha256": sha256(pdf_path),
            "fragmentos": len(docs),
            "articulos": len({d.metadata["articulo"] for d in docs if d.metadata["articulo"]}),
            "embed_model": config.EMBED_MODEL,
            "chunk_size": config.CHUNK_SIZE,
            "fecha": datetime.now().isoformat(timespec="seconds"),
        }
        INDEX_META.parent.mkdir(parents=True, exist_ok=True)
        INDEX_META.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        return meta

    # ---- recuperación -------------------------------------------------------
    def recuperar(self, pregunta: str, tema: str | None = None) -> list[Fuente]:
        consulta = pregunta if not tema or tema == "Otros" else f"{tema}: {pregunta}"
        pares = self.store.similarity_search_with_score(consulta, k=config.TOP_K)
        fuentes = []
        for doc, distancia in pares:  # distancia coseno -> similitud = 1 - distancia
            md = doc.metadata
            fuentes.append(Fuente(
                documento=md.get("documento", "Reglamento"), articulo=str(md.get("articulo", "")),
                capitulo=md.get("capitulo", ""), pagina=int(md.get("pagina", 0)),
                texto=doc.page_content, similitud=round(1 - float(distancia), 3)))
        return sorted(fuentes, key=lambda f: f.similitud, reverse=True)

    # ---- LLM ------------------------------------------------------------
    def _llm_ollama(self):
        from langchain_ollama import ChatOllama
        return ChatOllama(model=config.LLM_MODEL, base_url=config.OLLAMA_BASE_URL,
                          temperature=config.LLM_TEMPERATURE, num_predict=400)

    def _llm_groq(self):
        from langchain_groq import ChatGroq
        return ChatGroq(model=config.GROQ_MODEL, api_key=config.GROQ_API_KEY,
                        temperature=config.LLM_TEMPERATURE, max_tokens=400)

    def _generar(self, mensajes) -> tuple[str, str]:
        if self._llm is not None:
            return self._llm.invoke(mensajes).content, "test"
        if config.LLM_PROVIDER == "groq":
            return self._llm_groq().invoke(mensajes).content, f"groq:{config.GROQ_MODEL}"
        try:
            return self._llm_ollama().invoke(mensajes).content, f"ollama:{config.LLM_MODEL}"
        except Exception:
            if not config.GROQ_API_KEY:
                raise
            # Plan B comprometido en la EV3: si Ollama no responde, usamos Groq.
            return self._llm_groq().invoke(mensajes).content, f"groq:{config.GROQ_MODEL}"

    # ---- pipeline completo ---------------------------------------------------
    def responder(self, pregunta: str, tema: str | None = None) -> Resultado:
        t0 = time.perf_counter()
        pregunta = pregunta.strip()[: config.MAX_CHARS_PREGUNTA]
        if es_pregunta_sobre_reglamento(pregunta):  # no necesita búsqueda ni LLM
            return Resultado(pregunta, describir_reglamento(), "alta", 1.0, False,
                             round(time.perf_counter() - t0, 2), "sistema", [])
        fuentes = self.recuperar(pregunta, tema)
        mejor = fuentes[0].similitud if fuentes else 0.0
        confianza = nivel_confianza(mejor)

        if confianza == "baja":
            return Resultado(pregunta, MENSAJE_DERIVACION(), confianza, mejor, True,
                             round(time.perf_counter() - t0, 2), "sin-llm", fuentes)

        contexto = "\n\n---\n\n".join(
            f"[{f.cita()}]\n{f.texto}" for f in fuentes)
        mensajes = [("system", SYSTEM_PROMPT),
                    ("human", USER_PROMPT.format(contexto=contexto, pregunta=pregunta))]
        texto, modelo = self._generar(mensajes)
        texto = texto.strip()
        if RE_SIN_RESPUESTA.search(texto[:120]) and not RE_CITA.search(texto):
            # El LLM leyó los fragmentos y no encontró la respuesta: lo tratamos igual que una
            # similitud baja (derivamos), así no cuenta como respuesta válida en las métricas.
            return Resultado(pregunta, MENSAJE_DERIVACION(), "baja", mejor, True,
                             round(time.perf_counter() - t0, 2), modelo, fuentes, texto)
        return Resultado(pregunta, texto, confianza, mejor, False,
                         round(time.perf_counter() - t0, 2), modelo, fuentes)


def estado_ollama() -> tuple[bool, str]:
    """Comprueba si Ollama responde y si tiene los modelos necesarios."""
    import urllib.request
    try:
        with urllib.request.urlopen(f"{config.OLLAMA_BASE_URL}/api/tags", timeout=3) as r:
            modelos = [m["name"] for m in json.loads(r.read())["models"]]
    except Exception:
        return False, "Ollama no está corriendo (abre la app Ollama o ejecuta `ollama serve`)."
    faltan = [m for m in (config.LLM_MODEL, config.EMBED_MODEL)
              if not any(x.split(":")[0] == m.split(":")[0] for x in modelos)]
    if faltan:
        return False, "Faltan modelos en Ollama: " + ", ".join(f"`ollama pull {m}`" for m in faltan)
    return True, "Ollama OK"


if __name__ == "__main__":
    # Uso: python rag.py            -> indexa data/reglamento.pdf
    import sys
    pdf = Path(sys.argv[1]) if len(sys.argv) > 1 else config.PDF_PATH
    print(json.dumps(MotorRAG().indexar(pdf), ensure_ascii=False, indent=2))
