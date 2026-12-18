"""Configuración central de TrabajandoChicos.

Todos los valores se pueden cambiar con variables de entorno o con un archivo .env
(ver .env.example). Los valores por defecto son los comprometidos en la EV3.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# --- Rutas ---------------------------------------------------------------
DATA_DIR = BASE_DIR / "data"
PDF_PATH = Path(os.getenv("PDF_PATH", DATA_DIR / "reglamento.pdf"))
CHROMA_DIR = DATA_DIR / "chroma"
DB_PATH = DATA_DIR / "trabajandochicos.db"
EVAL_DIR = BASE_DIR / "eval"

# --- Modelos -------------------------------------------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "ollama")          # "ollama" o "groq"
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
LLM_MODEL = os.getenv("LLM_MODEL", "llama3.1:8b")            # alternativa: qwen2.5:7b
EMBED_MODEL = os.getenv("EMBED_MODEL", "bge-m3")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.1-8b-instant")  # respaldo si Ollama falla
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.1"))

# --- Parámetros del RAG (EV3) ---------------------------------------------
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "800"))       # caracteres por fragmento
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
TOP_K = int(os.getenv("TOP_K", "4"))                   # fragmentos recuperados
UMBRAL_MINIMO = float(os.getenv("UMBRAL_MINIMO", "0.55"))  # < umbral: no llama al LLM
UMBRAL_ALTO = float(os.getenv("UMBRAL_ALTO", "0.75"))      # >= alto: confianza alta
MAX_CHARS_PREGUNTA = 500
COLLECTION = "reglamento"

# --- App -----------------------------------------------------------------
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
TEMAS = ["Evaluación y notas", "Asistencia", "Titulación", "Convivencia", "Matrícula", "Otros"]
MOTIVOS = [
    "La información es incorrecta",
    "No cita el artículo correcto",
    "No entendí mi pregunta",
    "La respuesta es confusa",
]
CONTACTO_DERIVACION = "Asuntos Estudiantiles de tu sede"

# Identificación del reglamento cargado. Si se dejan vacíos, se detectan desde el PDF
# al indexar (título y año). También se pueden editar en Admin -> Reindexar.
REGLAMENTO_NOMBRE = os.getenv("REGLAMENTO_NOMBRE", "")      # ej. "Reglamento Académico INACAP"
REGLAMENTO_VIGENCIA = os.getenv("REGLAMENTO_VIGENCIA", "")  # ej. "2025 · vigente desde el 1er semestre"
