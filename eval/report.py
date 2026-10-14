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
         "no_passages": r["searched"] and not r.get("retrieved_contexts", True),
         "extra_tools": list(dict.fromkeys(t for t in r.get("tools", []) if t != "search_kb")),
         **{m: _value(r, m) for m in METRICS}, "errors": dict(r.get("errors") or {})}
        for r in rows
    ]


def _fmt(value: float | None) -> str:
    return "–" if value is None else f"{value:.2f}"


def _cold_note(meta: dict) -> str:
    """The meter counts only calls that missed the judge cache; say what a cold run costs."""
    cold, calls, expected = meta.get("judge_cost_cold_estimate_usd"), meta.get("judge_calls"), meta.get("judge_calls_expected_cold")
    if cold is None or not calls or not expected:
        return ""
    return f" ({calls} of ~{expected} calls were uncached; cold run ≈ ${cold:.2f})"


def render_markdown(rows: list[dict], meta: dict, summary: dict) -> str:
    languages = [k for k in summary if k != "all"]
    lines = [
        f"# RAGAs results: run {meta.get('run_id', '?')}",
        "",
        f"Judge `{meta.get('judge_model')}` · answer model `{meta.get('answer_model')}` · k = {meta.get('k')} passages per "
        f"search · judge cost ${meta.get('judge_cost_usd') or 0:.2f}" + _cold_note(meta),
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
        elif r.get("no_passages"):
            notes.append("no passages")
        if r["is_refusal"]:
            notes.append("said not covered")
        notes += [f"also used {tool}" for tool in r["extra_tools"]]
        notes += [f"{m}: {e}" for m, e in r["errors"].items()]
        lines.append(f"| {r['id']} | {r['language']} | " + " | ".join(_fmt(r[m]) for m in METRICS)
                     + f" | {'; '.join(notes)} |")
    return "\n".join(lines) + "\n"


def _strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [t for v in value.values() for t in _strings(v)]
    if isinstance(value, list):
        return [t for v in value for t in _strings(v)]
    return []


def assert_no_passage_text(written: str, samples: list[dict]) -> None:
    """Committed files must not carry licensed passages or answers that quote them: no run of LEAK_WINDOW characters
    from any passage or answer may appear in the written text, checked at every offset. JSON is also checked unescaped,
    because escaping (quotes, umlauts) would otherwise hide a copied run."""
    texts = [written]
    try:
        import json

        texts += _strings(json.loads(written))
    except ValueError:
        pass
    grams = {t[i:i + LEAK_WINDOW] for t in texts for i in range(len(t) - LEAK_WINDOW + 1)}
    for sample in samples:
        for text in [*sample["retrieved_contexts"], sample["response"]]:
            for i in range(len(text) - LEAK_WINDOW + 1):
                if text[i:i + LEAK_WINDOW] in grams:
                    raise AssertionError(f"{sample['id']}: passage or answer text would be committed: {text[i:i + LEAK_WINDOW]!r}")


def dedupe(contexts: list[str]) -> list[str]:
    """Passages repeated across searches count once, in first-seen order (RAGAs review I2)."""
    return list(dict.fromkeys(contexts))


ADAPT_CALLS = 5  # one-off German adaptation: Faithfulness has two prompts, the other three metrics one each


def expected_judge_calls(samples: list[dict]) -> int:
    """Judge calls of a cold run (empty cache), per the research note (section 6): faithfulness 2, answer relevancy 3
    (strictness), context precision one per passage, context recall 1, plus the adaptation. Retries come on top."""
    calls = ADAPT_CALLS
    for x in samples:
        k = len(x["retrieved_contexts"])
        calls += (2 + k + 1 if k else 0) + (0 if x["is_refusal"] else 3)
    return calls
