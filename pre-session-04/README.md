# Estimador con formulario y prompts versionados

El formulario de Streamlit envía un JSON tipado a FastAPI. El caso de uso renderiza los mensajes `system` y `user` con Jinja2 y llama a OpenAI mediante el puerto `LLMProvider`. La respuesta de `POST /estimate` contiene el texto en Markdown y la versión del prompt.

## Arranque en Windows

Ejecuta todos los comandos desde la raíz del proyecto, la carpeta que contiene este README. Copia `.env.example` a `.env` si hace falta y completa `OPENAI_API_KEY`.

En la primera terminal de PowerShell:

```powershell
uv sync --locked
uv run --locked python -m uvicorn app.main:app --reload --port 8766
```

En otra terminal:

```powershell
uv run --locked python -m streamlit run .\streamlit_app.py --server.address 127.0.0.1 --server.port 8502
```

Abre el [formulario](http://127.0.0.1:8502) o [Swagger](http://127.0.0.1:8766/docs). Si el backend usa otra dirección, define `ESTIMATOR_API_URL` en la terminal de Streamlit.

Puedes probar el formulario con esta descripción:

> Necesitamos un portal interno para registrar solicitudes de compra, aprobarlas según su importe y consultar su estado. El personal iniciará sesión con la cuenta corporativa.

Elige **Herramienta interna**, **Detallado** y **Tabla por fases**.

## Plantillas y pruebas

Las plantillas activas están en `app/prompts/estimation/v1/`. El loader recibe una versión y renderiza sus dos mensajes. El template del sistema incluye los ejemplos y adapta sus instrucciones al formato y detalle elegidos. [Referencia de Jinja2](https://jinja.palletsprojects.com/en/stable/templates/)

```powershell
uv run --locked python -m pytest
```

Las pruebas de plantilla validan el texto renderizado sin llamar al modelo. Las pruebas HTTP y del formulario usan respuestas simuladas.

