"""Runs the estimation graph on a transcript file through the HTTP endpoint.

    python scripts/run_graph.py examples/agent/sample_transcript_complex.txt [estimation_id]
"""

import json
import sys
from os import getenv
from pathlib import Path

import httpx

transcript = Path(sys.argv[1]).read_text(encoding="utf-8")
payload = {"transcript": transcript} | ({"estimation_id": sys.argv[2]} if len(sys.argv) > 2 else {})
with httpx.Client(base_url=getenv("ESTIMATOR_API_URL", "http://127.0.0.1:8766"), timeout=600) as client:
    response = client.post("/api/v1/estimate/graph", json=payload)
if response.is_error:
    raise SystemExit(f"Error {response.status_code}: {response.text}")
print(json.dumps(response.json(), ensure_ascii=False, indent=2))
