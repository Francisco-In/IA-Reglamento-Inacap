# TrabajandoChicos 🎓

**Tu asistente del Reglamento Académico INACAP.** Chatbot RAG que responde dudas de estudiantes
sobre el reglamento, cita el artículo de donde sale la respuesta y, si no está seguro, no inventa
y deriva a Asuntos Estudiantiles.

Proyecto de la asignatura *Aplicaciones de Inteligencia Artificial* (TI2082), INACAP.
Equipo: Roberto Mardones, Francisco Inostroza, Matías Gómez.

---

## ¿Qué hace?

| Pantalla (mockups EV3) | Dónde está en la app |
|---|---|
| 1. Inicio / acceso anónimo | **Inicio** |
| 2. Ingreso de la pregunta (máx. 500 caracteres + tema opcional) | **Consultar** |
| 3. Resultado de la IA: respuesta, fuente (capítulo, artículo, página) y confianza | **Consultar** |
| 4. Historial de la sesión + descarga .txt | **Historial** |
| 5. Encuesta 👍/👎 con motivo y comentario | **Consultar** (bajo cada respuesta) |
| 6. Login de administrador | **Admin** |
| 7. Panel de analítica, correcciones, export a Excel (.xlsx), reindexar | **Admin** |

### Cómo funciona la IA (RAG)

```
PDF reglamento ─► PyPDF ─► fragmentos por artículo (~800 car.) ─► bge-m3 ─► ChromaDB
                                                                              │
Pregunta ─► bge-m3 ─► búsqueda semántica (top-4, similitud coseno) ◄──────────┘
                │
                ├─ similitud < 0,55  ──► NO llama al LLM. Deriva a Asuntos Estudiantiles (confianza baja)
                └─ similitud ≥ 0,55  ──► Llama 3.1 8B (Ollama) responde SOLO con esos fragmentos
                                          y cita el artículo. Confianza alta ≥ 0,75 · media 0,55–0,75
```

- **Modelo de lenguaje:** `llama3.1:8b` en Ollama, local (las preguntas no salen del equipo).
  Si Ollama falla y hay `GROQ_API_KEY`, usa Groq como respaldo.
- **Embeddings:** `bge-m3` (multilingüe) en Ollama.
- **Persistencia:** SQLite `data/trabajandochicos.db`, con un registro anónimo por consulta
  (tema, confianza, similitud, latencia, modelo, versión del índice) y las encuestas/correcciones.
  No se guardan las conversaciones ni datos personales. El historial vive en la sesión del navegador.

---

## Requisitos

- Windows 10/11, macOS o Linux
- **Python 3.11 o superior**
- **Ollama** → https://ollama.com/download
- ~8 GB de RAM libres (Llama 3.1 8B). Con GPU NVIDIA responde mucho más rápido.

## Instalación (una vez)

```bash
# 1. Clonar el repositorio
git clone <URL-del-repo> trabajandochicos
cd trabajandochicos

# 2. Descargar los modelos en Ollama (con la app de Ollama abierta)
ollama pull llama3.1:8b
ollama pull bge-m3

# 3. Entorno virtual y dependencias
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS / Linux:
source .venv/bin/activate
pip install -r requirements.txt

# 4. Configuración (opcional, cambia la clave del admin)
copy .env.example .env        # en macOS/Linux: cp .env.example .env
```

5. **Poner el reglamento:** copia el PDF oficial del Reglamento Académico INACAP en
   `data/reglamento.pdf`.

6. **Indexar** (crea la base vectorial, tarda 1-2 minutos):

```bash
python rag.py
```

## Ejecutar

```bash
streamlit run app.py
```

Se abre en http://localhost:8501. En Windows también puedes hacer doble clic en `iniciar.bat`.

- Panel admin: pestaña **Admin**. Clave por defecto `admin123` (cámbiala en `.env` → `ADMIN_PASSWORD`).
- Para mostrar la app desde otro equipo (demo): `cloudflared tunnel --url http://localhost:8501`.

### ¿Qué reglamento está usando?

Si un estudiante pregunta *"¿qué reglamento estás usando?"* o *"¿de qué año es el reglamento?"*, la app
responde con el nombre, el año o versión y la fecha en que se cargó, sin llamar al LLM. Esos datos se
detectan desde el PDF al indexar y se pueden corregir en **Admin → Reindexar** (campos *Nombre del
reglamento* y *Año / versión*) o en `.env` (`REGLAMENTO_NOMBRE`, `REGLAMENTO_VIGENCIA`).

## Evaluar el modelo

El set de prueba está en `eval/preguntas_eval.csv`: 30 preguntas típicas de estudiantes, 25 que
sí están en el reglamento (con su artículo y palabras clave, verificados contra el Reglamento
Académico General del IP INACAP) y 5 fuera de alcance (arancel, biblioteca, gratuidad, wifi, fútbol),
para las que lo correcto es **derivar** a Asuntos Estudiantiles en vez de inventar una respuesta.

```bash
python evaluate.py --sugerir            # ayuda a completar 'articulo_esperado' (verificar con el PDF)
python evaluate.py --solo-recuperacion  # mide solo la búsqueda (rápido, sin LLM)
python evaluate.py --calibrar           # prueba umbrales 0,40-0,80 y recomienda UMBRAL_MINIMO
python evaluate.py                      # evaluación completa (búsqueda + respuesta del LLM)
```

Métricas que calcula (se guardan en `eval/metricas.json` y se ven en el panel Admin):

| Métrica | Qué mide | Meta EV3 |
|---|---|---|
| **% de aciertos** | respuesta correcta (artículo correcto en el top-4 + palabras clave) o derivación correcta | ≥ 85 % |
| Recall@4 | el artículo correcto está entre los 4 fragmentos recuperados | — |
| Falsos positivos | respondió una pregunta que no está en el reglamento | 0 |
| Falsos rechazos | derivó una pregunta que sí tenía respuesta | — |

Si el LLM responde "No encontré esta información…" aunque la similitud haya superado el umbral,
la consulta también se cuenta como derivada (y en la app se muestra el mensaje de derivación).
| Latencia media y p95 | segundos por respuesta | ≤ 10 s |

## Estructura

```
app.py            Interfaz Streamlit (7 pantallas de los mockups)
tema.py           Estilos: paleta INACAP, modo claro/oscuro, tamaño de letra
rag.py            Indexación del PDF y motor RAG (LangChain + ChromaDB + Ollama)
db.py             Persistencia SQLite (consultas anónimas y encuestas)
evaluate.py       Evaluación sobre el set de prueba
config.py         Parámetros (modelos, umbrales, rutas). Se sobrescriben con .env
eval/             Set de prueba y resultados
data/             reglamento.pdf, base vectorial y base SQLite (no se suben a Git)
docs/             Plan de ciclo de vida (MLOps) y material de la defensa
```

## Problemas frecuentes

| Problema | Solución |
|---|---|
| "Ollama no está corriendo" | Abre la app Ollama o ejecuta `ollama serve` |
| "Faltan modelos en Ollama" | `ollama pull llama3.1:8b` y `ollama pull bge-m3` |
| "El reglamento aún no está indexado" | Copia el PDF en `data/reglamento.pdf` y ejecuta `python rag.py` |
| Todo sale con confianza baja | Corre `python evaluate.py --calibrar` y pon el umbral recomendado en `UMBRAL_MINIMO` del `.env` |
| Respuestas lentas | Usa GPU, o prueba `LLM_MODEL=qwen2.5:7b`, o `LLM_PROVIDER=groq` |

## Limitaciones conocidas

- Solo conoce el reglamento cargado. No sabe de aranceles, normas propias de cada sede ni fechas.
- La calidad depende de que el PDF tenga texto extraíble (un PDF escaneado no sirve sin OCR).
- El umbral de 0,55 es una decisión de diseño: si se sube, hay menos errores pero más derivaciones.
- Las respuestas son orientativas. La fuente oficial es siempre el reglamento y Asuntos Estudiantiles.
