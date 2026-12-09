FROM python:3.11-slim
WORKDIR /srv
ENV UV_PROJECT_ENVIRONMENT=/opt/venv PATH=/opt/venv/bin:$PATH TIKTOKEN_CACHE_DIR=/opt/tiktoken HF_HOME=/opt/hf
RUN pip install --no-cache-dir uv
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
# El codificador se descarga al construir para no depender de la red al arrancar.
RUN python -c "import tiktoken; tiktoken.encoding_for_model('text-embedding-3-small')"
COPY app ./app
COPY scripts ./scripts
COPY data ./data
COPY evals ./evals
COPY alembic ./alembic
COPY alembic.ini query_examples.py ./
ENV PYTHONPATH=/srv
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8766"]
