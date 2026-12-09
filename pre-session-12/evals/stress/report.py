"""Genera las tablas de REPORT.md a partir del CSV. Los dos párrafos de lectura se escriben a mano."""

import csv
from pathlib import Path
from statistics import mean, quantiles

FOLDER = Path(__file__).resolve().parent
MARKER = "## Dónde empieza a romperse mi CAG y por qué"


def numbers(rows, key):
    return [float(row[key]) for row in rows if row[key] != ""]


def average(rows, key, digits=2):
    values = numbers(rows, key)
    return f"{mean(values):.{digits}f}" if values else "-"


def percentile(values, p):
    return f"{quantiles(values, n=100, method='inclusive')[p - 1]:.0f}" if len(values) > 1 else f"{values[0]:.0f}"


def table(header, body):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    return "\n".join(lines + ["| " + " | ".join(str(cell) for cell in row) + " |" for row in body])


def build_tables(all_rows):
    rows = [row for row in all_rows if not row["error"]]
    if not rows:
        raise SystemExit("El CSV no tiene turnos correctos.")
    groups = {}
    for row in rows:
        groups.setdefault((row["scenario"], int(row["attachment_kb"])), []).append(row)
    summary = []
    for (scenario, size), group in sorted(groups.items()):
        latency = numbers(group, "latency_ms")
        summary.append([scenario, size, len(group), percentile(latency, 50), percentile(latency, 95),
                        f"{sum(numbers(group, 'cost_usd')):.5f}", "no implementada", "no implementada",
                        average(group, "memory_recall"), average(group, "attachment_recall")])

    ordered = sorted(rows, key=lambda row: int(row["tokens_in"]))
    step = -(-len(ordered) // 5)
    latency_curve = [
        [f"{part[0]['tokens_in']}-{part[-1]['tokens_in']}", len(part), average(part, "latency_ms", 0)]
        for part in (ordered[i:i + step] for i in range(0, len(ordered), step))
    ]

    # Coste y memoria por turno solo sin adjunto, para no mezclar las dos variables.
    plain = [row for row in rows if row["attachment_kb"] == "0"]
    cost_curve = []
    for scenario in sorted({row["scenario"] for row in plain}):
        total = 0.0
        own = [row for row in plain if row["scenario"] == scenario]
        for turn in sorted({int(row["turn_index"]) for row in own}):
            at_turn = [row for row in own if int(row["turn_index"]) == turn]
            costs = numbers(at_turn, "cost_usd")
            total += mean(costs) if costs else 0
            cost_curve.append([scenario, turn, f"{total:.5f}"])
    recall_curve = [
        [scenario, n, average(at_n, "memory_recall"), average(at_n, "obsolete_present")]
        for scenario in sorted({row["scenario"] for row in plain})
        for n in (3, 6, 10, 20)
        if (at_n := [r for r in plain if r["scenario"] == scenario and int(r["turn_index"]) == n])
    ]

    return "\n\n".join([
        "# Stress test del CAG",
        f"Turnos correctos: {len(rows)}. Con error: {len(all_rows) - len(rows)}. Costo calculado con tarifa pico.",
        "## Resumen",
        table(["Escenario", "Adjunto KB", "Turnos", "P50 ms", "P95 ms", "Costo USD", "Caché exacta",
               "Caché semántica", "Recall memoria", "Recall adjunto"], summary),
        "## Latencia frente a tokens de entrada",
        table(["tokens_in", "Turnos", "Latencia media ms"], latency_curve),
        "## Costo acumulado por turno (sin adjunto)",
        table(["Escenario", "Turno", "USD acumulado"], cost_curve),
        "## Recall frente a N (sin adjunto)",
        table(["Escenario", "N", "Recall", "Datos obsoletos presentes"], recall_curve),
    ])


def main():
    with (FOLDER / "results.csv").open(encoding="utf-8", newline="") as handle:
        tables = build_tables(list(csv.DictReader(handle)))
    report = FOLDER / "REPORT.md"
    reading = f"{MARKER}\n\n_Pendiente: dos párrafos con cifras de las tablas._\n"
    if report.exists() and MARKER in (previous := report.read_text(encoding="utf-8")):
        reading = previous[previous.index(MARKER):]  # no se pisa lo escrito a mano
    report.write_text(f"{tables}\n\n{reading}", encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
