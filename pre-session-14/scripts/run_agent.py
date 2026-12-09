"""Runs the agent on a transcript file through the HTTP endpoint and prints the readable trace.

    python scripts/run_agent.py examples/agent/sample_transcript_complex.txt [output_file]
"""

import json
import sys
from os import getenv
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.agent.loop import TraceStep, format_trace  # noqa: E402


def main() -> None:
    transcript = Path(sys.argv[1]).read_text(encoding="utf-8")
    with httpx.Client(base_url=getenv("ESTIMATOR_API_URL", "http://127.0.0.1:8766"), timeout=600) as client:
        response = client.post("/api/v1/estimate/agent", json={"transcript": transcript})
    if response.is_error:
        raise SystemExit(f"Error {response.status_code}: {response.text}")
    body = response.json()
    estimate = body["estimate"]
    lines = [format_trace([TraceStep(**step) for step in body["trace"]]), "", "FINAL ESTIMATE", f"  {estimate['summary']}"]
    for component in estimate["components"]:
        flag = "  [UNBUDGETED]" if component["unbudgeted"] else ""
        lines.append(f"  - {component['name']}: {component['estimated_hours']:g} h{flag}  refs={component['reference_budget_ids']}")
    lines += [f"  total: {estimate['total_hours']:g} h", f"  assumptions: {json.dumps(estimate['assumptions'], ensure_ascii=False)}", "",
              f"iterations={body['iterations']} tool_calls={body['tool_calls']} total_matches_calculation={body['total_matches_calculation']} "
              f"model={body['model']} tokens_in={body['tokens_in']} tokens_out={body['tokens_out']} request_id={body['request_id']}"]
    text = "\n".join(lines)
    print(text)
    if len(sys.argv) > 2:
        Path(sys.argv[2]).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
