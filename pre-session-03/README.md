# Estimador CAG con Streamlit

Este ejercicio añade un chat al estimador hexagonal de Proyecto 1. Streamlit y FastAPI comparten el caso de uso, el prompt CAG y el adaptador de OpenAI dentro de esta carpeta. Cada envío se estima por separado y el historial queda visible durante la sesión del navegador.

## Arranque

Ejecuta los comandos desde la raíz del proyecto, la carpeta que contiene este README. Agrega tu clave en `OPENAI_API_KEY` dentro de `.env`. Si el archivo falta, créalo con `Copy-Item .env.example .env`. El modelo predeterminado es `gpt-6-luna`.

```powershell
uv sync --locked
uv run streamlit run streamlit_app.py --server.address 127.0.0.1
```

Abre [el chat](http://127.0.0.1:8501), pega el contenido de `transcripcion.txt` y envíalo. La estimación aparece conforme llegan los fragmentos de OpenAI. En el panel lateral puedes consultar el prompt, los ejemplos históricos y las métricas de la última estimación completa.

Streamlit llama al caso de uso directamente, por lo que el chat se puede ejecutar sin levantar un servidor FastAPI. Para probar la API por separado, ejecuta `uv run uvicorn app.main:app --reload --port 8765` y abre [Swagger](http://127.0.0.1:8765/docs).

## Pruebas

```powershell
uv run --locked python -m pytest
```

Las pruebas simulan el servicio de OpenAI para verificar el contrato REST, los fragmentos en streaming y el historial del chat.

