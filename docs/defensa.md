# Material para la defensa (5-7 min + 3 min de preguntas)

## Diapositivas (6)

1. **Problema y valor (1 min).** En la encuesta, el 80,6 % de 36 estudiantes tenía dudas sobre el reglamento, el 50 % tarda más de 30 minutos en resolverlas y el 86,1 % usaría un chatbot. TrabajandoChicos responde en segundos y cita el artículo.
2. **Demo en vivo (3 min).** Sin diapositiva, o una con solo la URL. Ver el guion abajo.
3. **Cómo procesa la IA (1 min).** El diagrama RAG del README: PDF → fragmentos por artículo → bge-m3 → ChromaDB → top-4 → umbral 0,55 → Llama 3.1 8B. Por qué RAG y no fine-tuning: el reglamento cambia, se necesita citar la fuente, es gratis y local.
4. **Evaluación del modelo.** % de aciertos en el set de 30 preguntas (meta ≥ 85 %), recall@4, falsos positivos, falsos rechazos y latencia media. Resultados reales (18-12-2026, llama3.1:8b + bge-m3, umbral 0,55 elegido con `evaluate.py --calibrar`):
   **70 % de aciertos** (21/30, meta 85 %), **recall@4 88 %**, **0 falsos positivos** (las 5 fuera de alcance se derivaron),
   7 falsos rechazos (el modelo dijo "no encontré" teniendo el artículo correcto; regla ya ajustada) y **latencia media 52 s**
   (el LLM corría en CPU; meta 10 s). Si te preguntan: el sistema prefiere derivar antes que inventar.
5. **Ciclo de vida.** Versionado (Git + hash del PDF + versión del índice), monitoreo (panel Admin), cuándo se reindexa y los roles. Ver `plan_ciclo_vida.md`.
6. **Riesgos y supuestos críticos (OBLIGATORIA) + limitaciones.**
   - *Supuestos:* el PDF oficial está vigente y tiene texto extraíble; los estudiantes preguntan sobre temas del reglamento; hay un PC con Ollama encendido (o Groq como respaldo).
   - *Riesgos:* alucinación (mitigación: responde solo con el contexto, umbral 0,55 y cita del artículo); reglamento desactualizado (mitigación: hash + reindexar); latencia sin GPU (mitigación: Groq o un modelo más chico); datos personales en el comentario (mitigación: aviso y sin login).
   - *Limitaciones observadas:* falsos rechazos con preguntas muy coloquiales, artículos largos cortados en varios fragmentos, normas propias de cada sede que no están en el reglamento, latencia del LLM local. *Completar con los casos reales que fallaron en la evaluación.*

## Guion de la demo en vivo (3 min) = guion del video de respaldo (≤ 2 min, versión corta)

1. **Inicio:** mostrar el acceso anónimo y el aviso. Clic en la pregunta frecuente «¿Con qué nota apruebo una asignatura?».
2. **Resultado:** leer la respuesta, mostrar la fuente (artículo y página), la confianza alta y «Ver texto del artículo».
3. **Pregunta propia:** escribir «¿Cómo justifico una inasistencia por enfermedad?» con el tema *Asistencia*.
4. **Fuera de alcance:** «¿Cuánto cuesta el arancel?» → confianza baja, no inventa y deriva a Asuntos Estudiantiles.
5. **Encuesta:** 👎 en una respuesta, elegir el motivo y escribir un comentario → mensaje «¡Gracias!».
6. **Historial:** mostrar las consultas de la sesión y descargar el .txt.
7. **Admin:** probar una clave incorrecta (acceso denegado) y luego la correcta. Mostrar % útiles, sin respuesta, tiempo medio, temas, la corrección recién enviada y la última evaluación. Exportar el .csv.

**Para grabar el video:** usar la barra de juegos de Windows (Win + G) u OBS, en 1080p. Hacer los pasos 1, 2, 4, 5 y 7 en menos de 2 minutos.

## Antes de la demo (checklist)

- [ ] Ollama abierto y con `llama3.1:8b` y `bge-m3` descargados
- [ ] Hacer una pregunta de "calentamiento" (la primera carga el modelo y tarda más)
- [x] El índice creado con el PDF real y `eval/metricas.json` actualizado
- [ ] Algunas consultas y encuestas de prueba para que el panel no se vea vacío
- [ ] El video de respaldo descargado en el equipo (no depender de internet)

## Preguntas técnicas probables (cada integrante debe responder una)

- ¿Qué es RAG y por qué no hacer fine-tuning? → El reglamento cambia y se necesita citar la fuente. Reindexar es barato; re-entrenar no.
- ¿Qué son los embeddings y la similitud coseno? → Vectores que representan el significado. Coseno = qué tan parecidos son dos vectores (1 = iguales).
- ¿Por qué el umbral es 0,55? → Es el equilibrio entre responder mal y derivar de más. Se calibra con el set de prueba.
- ¿Cómo evitan que invente? → Usa solo el contexto, si la similitud es baja no llama al LLM, siempre cita el artículo y la temperatura es 0,1.
- ¿Qué guardan y qué no? → Solo métricas anónimas y las correcciones que el usuario envía. No guarda conversaciones ni identidad.
- ¿Qué pasa si cambia el reglamento? → Se sube el PDF en Admin, se reindexa (con nueva versión y hash) y se corre la evaluación.
- ¿Qué métrica usaron y qué resultado obtuvieron? → El % de aciertos en el set de 30 preguntas, más el recall@4 y la latencia.
