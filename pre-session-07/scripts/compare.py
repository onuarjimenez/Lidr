"""Similitud coseno entre dos textos usando los embeddings de OpenAI."""

import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openai import OpenAIError  # noqa: E402

from app.config import Settings  # noqa: E402
from app.embedding_pipeline.embedder import OpenAIEmbedder  # noqa: E402


def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b)))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--text-a", required=True)
    parser.add_argument("--text-b", required=True)
    args = parser.parse_args()

    api_key = Settings().openai_api_key.get_secret_value().strip()
    if not api_key:
        raise SystemExit("Configura OPENAI_API_KEY en .env.")
    embedder = OpenAIEmbedder.from_api_key(api_key)
    try:
        similarity = cosine_similarity(embedder.embed_one(args.text_a), embedder.embed_one(args.text_b))
    except OpenAIError as exc:
        raise SystemExit(f"OpenAI devolvió un error: {exc}") from exc

    print(f"Text A: {args.text_a}\nText B: {args.text_b}\nCosine similarity: {similarity:.4f}")


if __name__ == "__main__":
    main()
