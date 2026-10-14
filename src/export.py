"""Conversation export (JSON, Markdown): what the user saw, without passage texts (licensed content stays in the app)."""

import json
from datetime import UTC, datetime

from src.rag.retriever import RetrievalResult
from src.tools.common import ToolRecord


def _sources(results) -> list[dict]:
    return [
        {"n": r.first_citation + i, "title": c.metadata.get("title"), "section": c.metadata.get("section"),
         "page": c.metadata.get("page"), "score": round(c.score, 3)}
        for r in results for i, c in enumerate(r.chunks)
    ]


def _tools(cards) -> list[dict]:
    out = []
    for card in cards:
        artifact = card.get("artifact")
        if isinstance(artifact, ToolRecord):
            entry = {"input": artifact.input, "output": artifact.output, "ok": artifact.ok}
        elif isinstance(artifact, RetrievalResult):
            entry = {"input": {"queries": artifact.steps.queries, "filters": artifact.steps.filters},
                     "output": f"{len(artifact.chunks)} passages", "ok": True}
        else:  # the call was rejected before the tool ran; its text is not exported (it could carry passages)
            entry = {"input": None, "output": "failed before the tool ran", "ok": False}
        out.append({"tool": card["tool"], **entry, "duration_s": card.get("duration_s")})
    return out


def export_records(messages: list[dict]) -> list[dict]:
    records = []
    for m in messages:
        record = {"role": m["role"], "content": m["content"]}
        status = m.get("status") or ("error" if m.get("error") else None)  # set by app.py: "refused" or "error"
        if status:
            record["status"] = status
        if m.get("results") is not None:
            record["sources"] = _sources(m["results"])
            record["tools"] = _tools(m.get("tools", []))
        if m.get("usage") is not None:
            u = m["usage"]
            record["usage"] = {"tokens": u.total_tokens, "cost_usd": u.cost, "by_model": u.by_model}
        records.append(record)
    return records


def to_json(messages) -> str:
    payload = {"exported_at": datetime.now(UTC).isoformat(timespec="seconds"), "messages": export_records(messages)}
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


def to_markdown(messages) -> str:
    lines = ["# MaKo Copilot conversation", ""]
    for r in export_records(messages):
        speaker = "You" if r["role"] == "user" else "MaKo Copilot"
        lines += [f"## {speaker}" + (f" ({r['status']})" if "status" in r else ""), "", r["content"], ""]
        if r.get("tools"):
            lines += ["**Tool calls:** " + ", ".join(t["tool"] for t in r["tools"]), ""]
        if r.get("sources"):
            lines += ["**Sources:**", *[f"- [{s['n']}] {s['title']} · {s['section']} · p. {s['page']}" for s in r["sources"]], ""]
        if r.get("usage"):
            cost = "n/a" if r["usage"]["cost_usd"] is None else f"${r['usage']['cost_usd']:.4f}"
            lines += [f"_{r['usage']['tokens']:,} tokens · {cost}_", ""]
    return "\n".join(lines)
