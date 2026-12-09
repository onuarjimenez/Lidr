"""Ejecuta cinco consultas contra POST /search y muestra los resultados."""

from os import getenv

import httpx

QUERIES = [
    ("Componente conocido", "REST API development with JWT authentication for financial sector"),
    ("Reformulación semántica", "secure backend service with token-based access control for banking applications"),
    ("Dominio distinto", "mobile application for restaurant reservations"),
    ("Consulta ambigua", "integration with external system"),
    ("Consulta muy específica", "migration from monolith to microservices architecture using Kubernetes"),
]


def main() -> None:
    with httpx.Client(base_url=getenv("ESTIMATOR_API_URL", "http://127.0.0.1:8766"), timeout=60) as client:
        for label, query in QUERIES:
            response = client.post("/search", json={"query": query, "k": 5})
            if response.is_error:
                raise SystemExit(f"Error {response.status_code}: {response.text}")
            body = response.json()
            print(f"\n=== {label}: {query} ({body['search_time_ms']} ms)")
            for item in body["results"]:
                preview = " ".join(item["content"].split())[:120]
                print(f"  #{item['chunk_id']:<4} {item['distance']:.4f} {item['chunk_type']}  {preview}")


if __name__ == "__main__":
    main()
