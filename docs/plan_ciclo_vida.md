# Plan de ciclo de vida (MLOps) · TrabajandoChicos

**Solución:** chatbot RAG sobre el Reglamento Académico INACAP. El modelo de lenguaje (Llama 3.1 8B)
y el de embeddings (bge-m3) son preentrenados. Lo que "aprende" y cambia en el tiempo es la
**base de conocimiento** (el PDF indexado), los **parámetros del RAG** y el **set de prueba**.

## 1. Versionado de modelo y datos

| Qué se versiona | Cómo |
|---|---|
| Código, prompt y parámetros (`config.py`, `rag.py`) | Git. Cada cambio en un commit con una etiqueta de versión (`v1.0`, `v1.1`…). |
| Modelos | Se fija el nombre y la etiqueta exacta en `.env` (`llama3.1:8b`, `bge-m3`). Cambiar de modelo es un cambio de versión que pasa por evaluación. |
| Datos: reglamento | Cada indexación genera `data/chroma/index_meta.json` con la versión (`vAAAAMMDD-HHMMSS`), el nombre del PDF, su **hash SHA-256**, el n.º de fragmentos y el modelo de embeddings. Los PDF anteriores se archivan con su fecha. |
| Datos: set de prueba | `eval/preguntas_eval.csv` en Git. Cada consulta en SQLite guarda la `version_indice` con que se respondió (trazabilidad). |
| Resultados | `eval/metricas.json` y `eval/resultados_<fecha>.csv` dejan registrado qué versión obtuvo qué métricas. |

## 2. Qué se monitorea

Desde el panel **Admin** (datos de SQLite), revisión semanal:

| Indicador | Meta | Alerta si… |
|---|---|---|
| % de respuestas útiles (👍) | ≥ 80 % | baja de 70 % dos semanas seguidas |
| % sin respuesta (derivadas) | ≤ 15 % | sube de 20 %. Señal de temas no cubiertos o de un umbral muy alto |
| Tiempo medio de respuesta | ≤ 10 s | supera 10 s |
| Correcciones 👎 pendientes | 0 sin revisar más de 7 días | se acumulan |
| Temas más consultados | — | aparece un tema nuevo con muchas derivaciones |
| % de aciertos en el set de prueba | ≥ 85 % | cae tras un cambio (regresión) |

## 3. Cuándo se "re-entrena" (re-indexa y re-evalúa)

No se re-entrenan los pesos del LLM. Se actualiza la base de conocimiento y se recalibra:

1. **Nueva versión del reglamento** (cambio de hash del PDF) → reindexar desde Admin y correr `python evaluate.py`.
2. **Las métricas cruzan una alerta** (ver tabla) → revisar las correcciones, ajustar el fragmentado, el prompt o el umbral y volver a evaluar.
3. **Cada 10 correcciones nuevas** agregadas al set de prueba (botón *Agregar al set de prueba*) → re-evaluar.
4. **Cambio de modelo** (por ejemplo Qwen 2.5 7B o una versión nueva de Llama) → solo se adopta si iguala o mejora el % de aciertos y la latencia.
5. **Revisión programada** al inicio de cada semestre, antes del periodo de más consultas.

**Regla de despliegue:** una versión nueva solo se publica si en el set de prueba logra ≥ 85 % de aciertos,
0 falsos positivos en las preguntas fuera de alcance y latencia media ≤ 10 s. Si no, se vuelve a la versión anterior
(el PDF y el commit anteriores están versionados).

## 4. Roles técnicos que sostienen la solución

| Rol | Responsabilidades | En el equipo |
|---|---|---|
| **Ingeniero/a de datos** | Obtener el PDF oficial, validar que tenga texto, fragmentar e indexar, mantener el set de prueba | Francisco Inostroza |
| **Ingeniero/a de ML / IA** | Prompt, umbrales, elección de modelos, correr la evaluación y analizar los errores | Roberto Mardones |
| **DevOps / MLOps** | Repositorio, entorno (Ollama, Python), despliegue y túnel, respaldos de la base SQLite, monitoreo del panel | Matías Gómez |
| **Dueño/a del contenido** (Asuntos Estudiantiles) | Avisar de cambios en el reglamento y validar las correcciones | Rol externo (institución) |

*Ajustar los nombres según el reparto real del equipo.*
