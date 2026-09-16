# Estimador CAG

Servicio FastAPI que recibe la transcripción de una reunión con cliente y devuelve una estimación de software generada por un LLM, usando **arquitectura CAG** (Cache-Augmented Generation): el corpus completo de estimaciones históricas se inyecta en el system prompt en cada llamada.

Sin base de datos. Sin retrieval. Sin persistencia. El servicio es stateless.

---

## Arquitectura

```
POST /api/v1/estimate
        │
        ▼
routers/estimations.py      adaptador HTTP — valida y serializa
        │
        ▼
services/llm_service.py     lógica de negocio — construye el prompt, llama al SDK
        │           │
        ▼           ▼
context/examples   config.py
 (corpus CAG)      (.env)
```

Las dependencias van en una sola dirección. El router no sabe qué SDK hay detrás; el servicio no sabe que existe HTTP; el contexto es data pura sin dependencias. `llm_service` es el único punto de variación del sistema: cambiar de proveedor toca un archivo.

### Por qué CAG y no RAG

El corpus de referencia son tres estimaciones previas: unos 1.800 tokens. Cabe holgadamente en la ventana de contexto de 200K de Haiku 4.5. Montar un índice vectorial para eso sería infraestructura sin retorno.

El umbral está en el coste por petición. Con 3 ejemplos, el contexto añade ~0,002 USD por llamada. Con 200 ejemplos sería insostenible, y ahí toca migrar a RAG.

---

## Requisitos

- Python 3.11+
- [uv](https://docs.astral.sh/uv/getting-started/installation/)
- API key de Anthropic (o de OpenAI)

## Instalación

```bash
git clone <URL_DEL_REPO>
cd estimador-cag

uv sync --all-groups

cp .env.example .env
# editar .env y poner ANTHROPIC_API_KEY
```

## Ejecución

```bash
uv run uvicorn app.main:app --reload
```

- API: http://localhost:8000
- Swagger: http://localhost:8000/docs
- Health: http://localhost:8000/health

## Prueba

```bash
curl -X POST http://localhost:8000/api/v1/estimate \
  -H "Content-Type: application/json" \
  -d "$(jq -Rs '{transcription: .}' samples/transcripcion.txt)"
```

Sin `jq`:

```bash
curl -X POST http://localhost:8000/api/v1/estimate \
  -H "Content-Type: application/json" \
  -d '{"transcription": "En la reunión con el equipo de marketing, el cliente explicó que necesita una landing page con formulario de contacto, integración con su CRM actual (HubSpot), y una sección de blog con editor WYSIWYG. El plazo ideal sería tenerlo listo en 4 semanas. El diseño ya existe en Figma."}'
```

### Response

```json
{
  "estimation": "## Estimación: ...",
  "model": "claude-haiku-4-5-20251001",
  "provider": "anthropic",
  "input_tokens": 2143,
  "output_tokens": 812,
  "estimated_cost_usd": 0.006203,
  "context_examples": 3,
  "generated_at": "2026-09-15T14:22:31.004Z"
}
```

---

## Validación automática

```bash
uv run pytest -v
```

Los tests verifican, sin gastar tokens:

- que existe cada archivo de la estructura requerida
- que `.env` está en `.gitignore`
- que hay al menos dos ejemplos de contexto
- **que el corpus está realmente dentro del system prompt** — el invariante de CAG
- que `/health` responde 200 y `/docs` está accesible
- que el endpoint valida la entrada y cumple el contrato del response

El pipeline en `.github/workflows/ci.yml` corre esos tests, comprueba que `.env` no está versionado y hace un smoke test arrancando el servidor real contra `/health`.

---

## Configuración

| Variable | Por defecto | Descripción |
|---|---|---|
| `LLM_PROVIDER` | `anthropic` | `anthropic` \| `openai` |
| `LLM_MODEL` | `claude-haiku-4-5-20251001` | ID del modelo |
| `LLM_MAX_TOKENS` | `2000` | Tope de salida |
| `LLM_TEMPERATURE` | `0.3` | Baja: las estimaciones deben ser reproducibles |
| `ANTHROPIC_API_KEY` | — | Requerida si el proveedor es Anthropic |
| `OPENAI_API_KEY` | — | Requerida si el proveedor es OpenAI |

Para cambiar a OpenAI basta con `LLM_PROVIDER=openai` y `LLM_MODEL=gpt-4o-mini`. No hay que tocar código.

`claude-haiku-4-5-20251001` es el ID fijado a una versión concreta. El alias `claude-haiku-4-5` también funciona, pero apunta a la última revisión: usar el fijado hace las estimaciones reproducibles entre ejecuciones.

---

## Estructura

```
estimador-cag/
├── app/
│   ├── main.py                 composition root, /health, Swagger
│   ├── config.py               Pydantic BaseSettings
│   ├── routers/estimations.py  endpoint + schemas
│   ├── services/llm_service.py prompt CAG + despacho por proveedor
│   └── context/examples.py     corpus estático
├── tests/test_app.py
├── samples/transcripcion.txt
├── .github/workflows/ci.yml
├── .env.example
├── .gitignore
└── pyproject.toml
```

---

## Siguientes pasos

- **Prompt caching**: el system prompt es idéntico en cada llamada, así que es candidato directo a `cache_control: ephemeral`. Requiere superar el mínimo de tokens cacheables, que con 3 ejemplos aún no se alcanza — funcionará cuando el corpus crezca.
- **Salida estructurada**: hoy la estimación es markdown libre. Forzarla a JSON con tool use permitiría validar el total, comparar entre ejecuciones y alimentar un dashboard.
- **Evaluación**: no hay forma objetiva de medir si una estimación es buena. Un set de transcripciones con estimación de referencia y un juez LLM daría una señal.
- **Migración a RAG**: cuando el corpus deje de caber cómodamente.
