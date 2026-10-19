"""Does the RAGAs judge discriminate? Spread of every metric across the committed runs (#56, Sprint 1 review).

    uv run python -m eval.judge_spread

Reads only the committed eval/results/*.json, so the numbers in docs/evaluation.md › "Does the judge discriminate?"
can be reproduced without new judge calls.
"""

import json
import statistics
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
METRICS = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")


def load_rows(paths: list[Path]) -> list[tuple[str, list[dict]]]:
    runs = []
    for path in paths:
        data = json.loads(path.read_text(encoding="utf-8"))
        runs.append((data.get("meta", {}).get("run_id", path.stem), data.get("rows", [])))
    return runs


def spread(rows: list[dict]) -> dict[str, dict]:
    """Per metric: number of scores, min, max, sample standard deviation, how many are 1.00 and how many below 0.5.
    None (a refusal skips answer relevancy; a turn without search skips the context metrics) is not a score."""
    result = {}
    for metric in METRICS:
        values = [float(r[metric]) for r in rows if r.get(metric) is not None]
        result[metric] = {
            "n": len(values),
            "min": round(min(values), 2) if values else None,
            "max": round(max(values), 2) if values else None,
            "stdev": round(statistics.stdev(values), 3) if len(values) > 1 else 0.0,
            "at_1": sum(1 for v in values if v >= 0.995),
            "below_half": sum(1 for v in values if v < 0.5),
        }
    return result


def table(title: str, stats: dict[str, dict]) -> str:
    lines = [f"**{title}**", "", "| Metric | Scores | Min | Max | Std. dev. | At 1.00 | Below 0.5 |", "|---|---|---|---|---|---|---|"]
    for metric, s in stats.items():
        lines.append(f"| {metric} | {s['n']} | {s['min']} | {s['max']} | {s['stdev']} | {s['at_1']} | {s['below_half']} |")
    return "\n".join(lines)


def main() -> None:
    runs = load_rows(sorted(RESULTS.glob("*.json")))
    every = [row for _, rows in runs for row in rows]
    print(table(f"All {len(runs)} committed runs × 15 questions", spread(every)))
    print()
    latest_id, latest = runs[-1]
    print(table(f"Latest run ({latest_id})", spread(latest)))


if __name__ == "__main__":
    main()
