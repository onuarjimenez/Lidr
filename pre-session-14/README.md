# Estimador conversacional con búsqueda semántica

Cada conversación tiene un `session_id`. El servicio guarda en memoria del proceso dos cosas separadas:

- **Historial:** los mensajes que se reenvían al modelo, limitados por una ventana deslizante (`MAX_TURNS=6`, contando el turno actual).
- **`project_metadata`:** nombre, equipo, tecnologías y alcance. Se inyecta en el prompt de sistema (`app/prompts/estimation/v2/`) y no se pierde cuando el historial se recorta.

## Decisiones

- **Adjuntos, camino B (extracción local)** con `pypdf` y `python-docx`: no depende de las capacidades del proveedor y deja el texto listo para el chunking de RAG. Límites: 5 archivos y 5 MB cada uno; el texto por encima de 60.000 caracteres en total se trunca. No hace OCR, así que un PDF escaneado se rechaza.
- **`project_metadata` con LLM extractor:** una segunda llamada en modo JSON. Es más robusta que las expresiones regulares con texto libre, a cambio de una llamada más por turno. Si falla, se conserva la memoria anterior y la estimación se entrega igual.
- **Proveedor:** OpenAI.
- **Memoria volátil:** se pierde al reiniciar y no se comparte entre procesos (usa un solo worker). Se guardan 100 sesiones como máximo.

## Arranque en Windows

Ejecuta los comandos desde la raíz del proyecto. Copia `.env.example` a `.env` y completa `OPENAI_API_KEY`.

```powershell
uv sync --locked
uv run --locked python -m uvicorn app.main:app --reload --port 8766
```

En otra terminal:

```powershell
uv run --locked python -m streamlit run .\streamlit_app.py --server.address 127.0.0.1 --server.port 8502
```

Abre el [chat](http://127.0.0.1:8502) o [Swagger](http://127.0.0.1:8766/docs).

## API

- `POST /sessions` devuelve `{"session_id": "..."}`.
- `POST /sessions/{session_id}/estimate` recibe `multipart/form-data`: `transcript`, `attachments` (opcional), `project_type`, `detail_level` y `output_format`.
- `POST /estimate` sigue disponible, sin memoria.

## Pruebas

```powershell
uv run --locked python -m pytest
```

Usan un modelo simulado: no llaman a OpenAI.

## Stress test

Cada turno registra un evento `turn_observed` y `GET /sessions/{id}` devuelve el último. Resumen, anclas, tier y cachés propias **no están implementados**: aparecen como 0, `none` o "no implementada". La caché de contexto del servidor de OpenAI sí se refleja en el costo.

**Estas ejecuciones llaman a OpenAI y se pagan.** Con `--dry-run` solo se cuentan las llamadas. Con el servidor iniciado en el puerto 8766:

```powershell
uv run --locked python -m evals.stress.run --http http://127.0.0.1:8766 --turns 3
uv run --locked python -m evals.stress.run --http http://127.0.0.1:8766 --attachment-sizes 0 --repeats 1 --turns 20 --append
uv run --locked python -m evals.stress.report
```

La primera orden mide los cinco tamaños (135 turnos) y la segunda las conversaciones largas (60 turnos). Después, escribe a mano los dos párrafos al final de `evals/stress/REPORT.md`.

## Búsqueda semántica con pgvector

Requiere `OPENAI_API_KEY` en `.env` para ingestar y buscar (**se paga**). `data/budgets_sample.json` es el corpus oficial del programa (17 presupuestos, 60 componentes), tomado de la rama `session_08` del curso.

```powershell
docker compose up --build -d postgres
docker compose run --rm ai_service alembic upgrade head
docker compose up --build -d ai_service
docker compose run --rm ai_service python scripts/ingest_corpus.py
[Console]::OutputEncoding = [Text.Encoding]::UTF8  # conserva las tildes
docker compose run --rm ai_service python query_examples.py | Out-File -Encoding utf8 output_examples.txt
docker compose down
```

PostgreSQL queda en `127.0.0.1:5433` (cambiable con `POSTGRES_PORT`) para no chocar con otra instalación en el 5432. `docker compose down` conserva los datos; `down -v` los borra.

- `POST /embeddings/ingest`: `source_path`, `document_type` y `content` (un presupuesto). Responde 409 si el `source_path` ya existe.
- `POST /search`: `query` y `k`. Devuelve los `k` chunks con menor distancia coseno.

### Decisiones

- **Dos tablas:** un presupuesto produce varios chunks. Así los datos del documento no se repiten en cada fila, hay integridad referencial y `ON DELETE CASCADE` borra sus chunks.
- **`metadata` en JSONB:** lo estable va en columnas tipadas; lo que el chunker puede ampliar (sector, tecnologías) no obliga a migrar el esquema. En `chunks` tiene un índice GIN.
- **Distancia coseno:** compara la dirección de los vectores, que es lo que refleja el significado. Los embeddings de OpenAI están normalizados, así que producto interno y L2 ordenarían igual; coseno es la convención habitual y coincidirá con `vector_cosine_ops` cuando se indexe.
- **Sin índice vectorial:** con este volumen el recorrido secuencial basta, es exacto y sirve de referencia para medir después el efecto de un índice.

## Pruebas con base de datos

Las pruebas de base de datos se omiten si no existe `TEST_DATABASE_URL`. **Vacían las tablas**, así que solo aceptan una base cuyo nombre termine en `_test`.

## Búsqueda híbrida y reranking (sesión 10)

`POST /search` admite `mode` (`vector` o `hybrid`) y `rerank` (`true` o `false`; si se omite, usa `RERANK_ENABLED`). Variables opcionales: `RERANK_ENABLED`, `RERANKER_MODEL`, `RECALL_K` (50) y `RRF_K` (60). La parte léxica une las palabras de la consulta con OR.

```powershell
docker compose up --build -d postgres
docker compose run --rm ai_service alembic upgrade head
docker compose up --build -d ai_service
docker compose exec ai_service python -m app.retrieval.verify_reranker
docker compose exec ai_service python scripts/ingest_corpus.py
docker compose exec ai_service python scripts/eval_retrieval.py
```

La evaluación tarda unos 10 minutos en CPU. Resultados y conclusiones en `evals/retrieval/RESULTS.md`. El wrapper del reranker (`app/retrieval/reranker.py`) y su verificación son material entregado por el curso.

## Generación con citación verificable (sesión 11)

`POST /api/v1/estimate/rag` con `{"description": "...", "k": 8}` recupera los chunks más cercanos, genera una estimación con la Responses API (`client.responses.parse`) y devuelve cada línea con sus fuentes (`chunk_id`, `document_id`, `evidence`), más un `citation_report`: líneas fundamentadas, con citación colgante o sin datos suficientes. Las líneas sin soporte llevan 0 horas. Cada petición lleva un `request_id` (cabecera `x-request-id` o generado) que aparece en todos sus logs.

```powershell
docker compose up --build -d postgres
docker compose run --rm ai_service alembic upgrade head
docker compose up --build -d ai_service
docker compose exec ai_service python scripts/ingest_corpus.py
uv run --locked --group eval python scripts/eval_ragas.py
```

RAGAS está en el grupo opcional `eval` y no entra en la imagen del servicio. Resultados y nota en `evals/generation/RESULTS.md`. Las respuestas de referencia están en `evals/retrieval/golden_set.json` (campo `ground_truth`).

## Agente de estimación (sesión 12)

`POST /api/v1/estimate/agent` con `{"transcript": "..."}` ejecuta un bucle escrito a mano sobre la Responses API: el modelo decide, el servicio ejecuta las herramientas `search_budgets` (envuelve la búsqueda vectorial) y `calculate_estimate` (función determinista), y repite hasta tener la estimación. Devuelve la estimación estructurada y la traza paso a paso. Variables: `AGENT_MODEL` (`gpt-5`), `AGENT_REASONING_EFFORT` (`medium`), `AGENT_MAX_ITERATIONS` (15).

```powershell
docker compose up --build -d postgres
docker compose run --rm ai_service alembic upgrade head
docker compose up --build -d ai_service
docker compose exec ai_service python scripts/ingest_corpus.py
uv run --locked python scripts/run_agent.py examples/agent/sample_transcript_complex.txt evals/agent/trace_complex.txt
```

Para depurar con poco gasto: `AGENT_MODEL=gpt-5-mini` y `sample_transcript_simple.txt`. Notas y traza en `evals/agent/`. Las transcripciones de ejemplo son material del curso.

## Grafo de estimación con LangGraph (sesión 13)

`POST /api/v1/estimate/graph` con `{"transcript": "...", "estimation_id": "opcional"}` ejecuta un grafo de LangGraph: `extract_requirements`, `classify_components`, `search_budgets`, `generate_estimate` y `validate_and_consolidate`, con una arista condicional final hacia `needs_review`. Devuelve la estimación y su `status` (`validated` o `needs_review`). El estado es un `TypedDict` (`app/graph/state.py`) y cada ejecución se guarda en el Postgres del proyecto bajo un `thread_id` (el `estimation_id`).

La observabilidad usa Logfire. Sin `LOGFIRE_TOKEN` las trazas solo se imprimen en la consola del servicio; con token, se envían a Logfire.

```powershell
docker compose up --build -d postgres
docker compose run --rm ai_service alembic upgrade head
docker compose up --build -d ai_service
docker compose exec ai_service python scripts/ingest_corpus.py
uv run --locked python scripts/run_graph.py examples/agent/sample_transcript_complex.txt mi-estimacion-001
docker compose logs ai_service   # traza con un span por nodo
```

Notas y traza de una ejecución real en `evals/graph/`. En Windows, el checkpointer asíncrono necesita el bucle de eventos de Linux: por eso se ejecuta en Docker.

## Sistema multi-agente con pausa humana (sesión 14)

`POST /api/v1/estimate/multiagent` con `{"transcript": "...", "estimation_id": "opcional"}` ejecuta un supervisor (`StateGraph` + `Command`, sin librerías de supervisor) que coordina cuatro especialistas, cada uno con acceso solo a sus herramientas: `requirements_extractor` (ninguna), `budget_searcher` (`search_budgets`), `estimate_generator` (`calculate_estimate`) y `coherence_validator` (`validate_estimate`). Si la confianza es menor que `CONFIDENCE_THRESHOLD` (0,5), la estimación cae fuera del rango histórico o no hay precedentes, el grafo se pausa con `interrupt()` y responde `status = "awaiting_human_review"`. El estado queda en el checkpoint de Postgres.

Para continuar: `POST /api/v1/estimate/multiagent/{estimation_id}/resume` con `{"decision": "approve" | "adjust" | "reject", "component_hours": {"Componente": 120}, "comment": "..."}` (`component_hours` solo para `adjust`). Estados finales: `validated`, `needs_review`, `approved_by_human`, `adjusted_by_human`, `rejected`.

```powershell
docker compose up --build -d postgres
docker compose run --rm ai_service alembic upgrade head
docker compose up --build -d ai_service
docker compose exec ai_service python scripts/ingest_corpus.py
# con examples/agent/sample_transcript_edge_case.txt debe quedar en awaiting_human_review
```

Cada acción de agente se audita con structlog (`agent_action`, `agent_action_denied`). Notas y traza en `evals/multiagent/`.
