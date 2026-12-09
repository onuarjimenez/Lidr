"""Cliente para el trace de la sesión 9. No cambia el sistema: solo lo llama y guarda las respuestas."""

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx  # noqa: E402
import tiktoken  # noqa: E402

from app.config import Settings  # noqa: E402
from app.embedding_pipeline.embedder import OpenAIEmbedder  # noqa: E402

TRANSCRIPT = ROOT / "examples/transcripts/02_ambiguous.txt"
OUTPUT = ROOT / "trace_s09_output.txt"


def main() -> None:
    api_key = Settings().openai_api_key.get_secret_value().strip()
    if not api_key:
        raise SystemExit("Configura OPENAI_API_KEY en .env.")
    text = TRANSCRIPT.read_text(encoding="utf-8")
    vector = OpenAIEmbedder.from_api_key(api_key).embed_one(text)
    tokens = len(tiktoken.encoding_for_model("text-embedding-3-small").encode(text))

    response = httpx.post("http://127.0.0.1:8766/search", json={"query": text, "k": 5}, timeout=60)
    response.raise_for_status()

    OUTPUT.write_text(
        f"# Paso 1\nchars={len(text)} tokens={tokens} dimension={len(vector)} "
        f"norm={math.sqrt(sum(x * x for x in vector)):.6f} first={vector[0]} last={vector[-1]}\n\n"
        f"# Paso 2: POST /search k=5\n{json.dumps(response.json(), ensure_ascii=False, indent=2)}\n",
        encoding="utf-8",
    )
    print(OUTPUT)


if __name__ == "__main__":
    main()
