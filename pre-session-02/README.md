# Estimador CAG

API FastAPI que genera estimaciones de software en español a partir de transcripciones de reuniones. El caso de uso inyecta dos estimaciones históricas ficticias como contexto estático en cada llamada a OpenAI. La API devuelve la estimación en Markdown dentro de una respuesta JSON.

## Arrancar en Windows

Requisitos: Python 3.11 o superior, `uv` y una clave de la [plataforma OpenAI](https://platform.openai.com/api-keys).

Ejecuta los comandos desde la raíz del proyecto, la carpeta que contiene este README. Abre el archivo `.env` y agrega tu clave en `OPENAI_API_KEY`. Si acabas de clonar el repositorio, crea el archivo con `Copy-Item .env.example .env`. El modelo predeterminado es `gpt-6-luna`. Puedes cambiarlo con `LLM_MODEL`.

```powershell
uv sync --locked
uv run uvicorn app.main:app --reload --port 8765
```

Abre [Swagger](http://127.0.0.1:8765/docs) o prueba con PowerShell desde otra terminal en la raíz del proyecto.

```powershell
Invoke-RestMethod http://127.0.0.1:8765/health

$body = @{ transcription = Get-Content -Raw -Encoding utf8 .\transcripcion.txt } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8765/api/v1/estimate -ContentType 'application/json; charset=utf-8' -Body $body
```

`GET /health` comprueba que la API está disponible. `POST /api/v1/estimate` devuelve `estimation`, `model` y `provider`. Los cuerpos inválidos reciben 422, una clave ausente recibe 503 y un fallo de OpenAI recibe 502.

## Arquitectura hexagonal

- `app/routers/` y `app/schemas.py` reciben y validan el JSON y serializan la respuesta.
- `app/application/estimate_project.py` arma el mensaje de sistema con los ejemplos de `app/context/` y pasa la transcripción como mensaje de usuario.
- `app/domain/` define el puerto `LLMProvider` y el resultado que espera el caso de uso.
- `app/providers/` implementa el puerto para OpenAI con el SDK compatible. [Documentación de OpenAI](https://developers.openai.com/api/docs)
- `app/dependencies.py` conecta el adaptador con el caso de uso y `app/config.py` carga la configuración.

El proyecto funciona con contexto en memoria, sin base de datos ni recuperación de documentos.

## Validación

```powershell
uv run --locked python -m pytest
```

El pipeline en `.github/workflows/ci.yml` ejecuta las pruebas en cada push o pull request de GitHub. Comprueba la estructura, la documentación HTTP, la carga de configuración y el contrato de la API. Simula la respuesta de OpenAI para comprobar el cuerpo enviado por el SDK sin usar una clave real ni consumir créditos.

