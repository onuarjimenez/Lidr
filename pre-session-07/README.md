# Estimador conversacional con pipeline de embeddings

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

## Pipeline de embeddings

`app/embedding_pipeline/` parte cada presupuesto en un chunk por componente y genera sus vectores con `text-embedding-3-small`. No los guarda. Requiere `OPENAI_API_KEY` en `.env`. **Estas llamadas se pagan.**

`data/budgets_sample.json` es el corpus oficial del programa (17 presupuestos, 60 componentes), tomado de la rama `session_08` del curso.

### Con Docker

```powershell
docker compose up --build -d
docker compose exec servicio_ia python scripts/compare.py --text-a "Backend services" --text-b "API development"
$corpus = Get-Content -Raw -Encoding utf8 .\data\budgets_sample.json
$body = [Text.Encoding]::UTF8.GetBytes('{"budgets":' + $corpus + '}')
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8766/embeddings/ingest -ContentType 'application/json' -Body $body
docker compose down
```

### Sin Docker

```powershell
uv run --locked python scripts/compare.py --text-a "Backend services" --text-b "API development"
```

Para el endpoint, arranca el servidor como se indica arriba y usa la orden `Invoke-RestMethod` o [Swagger](http://127.0.0.1:8766/docs).
