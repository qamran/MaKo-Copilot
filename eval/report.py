"""Aggregation and the Markdown report for the RAGAs scores. Pure Python: no ragas import, so the app's test suite
covers it. Nothing here may write a question's answer or its passages: those can quote licensed text."""

import math
import re

METRICS = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")
LEAK_WINDOW = 40  # no run of this many passage or answer characters may appear in a committed file
LABELS = {
    "faithfulness": "Faithfulness",
    "answer_relevancy": "Answer relevancy",
    "context_precision": "Context precision",
    "context_recall": "Context recall",
}


# The agent prompt ends every answer with "operational help, not legal advice; the cited PDF is binding". The judge
# would count that sentence as claims the passages don't support, so it is removed before scoring. The sentence starts
# after the last sentence end or citation and never spans a citation bracket.
_DISCLAIMER = re.compile(r"(?:(?<=[.!?\]])|^)\s*(?:[—–-]\s*)?[^.!?\n\[\]]*(?:keine Rechtsberatung|not legal advice)[^\n]*$")


def strip_disclaimer(response: str) -> str:
    return _DISCLAIMER.sub("", response).rstrip()


def _value(row: dict, metric: str) -> float | None:
    value = row.get(metric)
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return float(value)


def _summary(rows: list[dict]) -> dict:
    out = {}
    for metric in METRICS:
        values = [v for v in (_value(r, metric) for r in rows) if v is not None]
        out[metric] = {"mean": sum(values) / len(values) if values else None, "n": len(values),
                       "missing": len(rows) - len(values)}
    return out


def aggregate(rows: list[dict]) -> dict:
    """Mean, count and missing per metric: overall ('all') and per question language."""
    summary = {"all": _summary(rows)}
    for language in sorted({r["language"] for r in rows}):
        summary[language] = _summary([r for r in rows if r["language"] == language])
    return summary


def public_rows(rows: list[dict]) -> list[dict]:
    """What may be committed: ids, flags, scores and error types. No question answers, no passages."""
    return [
        {"id": r["id"], "language": r["language"], "searched": r["searched"], "is_refusal": r["is_refusal"],
         "extra_tools": list(dict.fromkeys(t for t in r.get("tools", []) if t != "search_kb")),
         **{m: _value(r, m) for m in METRICS}, "errors": dict(r.get("errors") or {})}
        for r in rows
    ]


def _fmt(value: float | None) -> str:
    return "–" if value is None else f"{value:.2f}"


def render_markdown(rows: list[dict], meta: dict, summary: dict) -> str:
    languages = [k for k in summary if k != "all"]
    lines = [
        f"# RAGAs results: run {meta.get('run_id', '?')}",
        "",
        f"Judge `{meta.get('judge_model')}` · answer model `{meta.get('answer_model')}` · k = {meta.get('k')} passages per "
        f"search · judge cost ${meta.get('judge_cost_usd') or 0:.2f}",
        "",
        "## Summary",
        "",
        "| Metric | All | " + " | ".join(languages) + " |",
        "|---|---|" + "---|" * len(languages),
    ]
    for metric in METRICS:
        cells = [summary["all"][metric]] + [summary[lang][metric] for lang in languages]
        lines.append(f"| {LABELS[metric]} | " + " | ".join(f"{_fmt(c['mean'])} (n={c['n']})" for c in cells) + " |")
    lines += [
        "",
        "## Per question",
        "",
        "| Question | Lang | " + " | ".join(LABELS[m] for m in METRICS) + " | Notes |",
        "|---|---|" + "---|" * len(METRICS) + "---|",
    ]
    for r in public_rows(rows):
        notes = []
        if not r["searched"]:
            notes.append("no search")
        if r["is_refusal"]:
            notes.append("said not covered")
        notes += [f"also used {tool}" for tool in r["extra_tools"]]
        notes += [f"{m}: {e}" for m, e in r["errors"].items()]
        lines.append(f"| {r['id']} | {r['language']} | " + " | ".join(_fmt(r[m]) for m in METRICS)
                     + f" | {'; '.join(notes)} |")
    return "\n".join(lines) + "\n"


def assert_no_passage_text(written: str, samples: list[dict]) -> None:
    """Committed files must not carry licensed passages or answers that quote them."""
    for sample in samples:
        for text in [*sample["retrieved_contexts"], sample["response"]]:
            for start in range(0, max(len(text) - LEAK_WINDOW, 0) + 1, LEAK_WINDOW // 2):
                window = text[start:start + LEAK_WINDOW]
                if len(window) == LEAK_WINDOW and window in written:
                    raise AssertionError(f"{sample['id']}: passage or answer text would be committed: {window!r}")
