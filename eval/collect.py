"""Step 1 of the RAGAs evaluation: run the real agent on the golden questions and save what it answered and read.

Runs in the app's environment (the agent, retriever and models are the app's own):

    uv run python -m eval.collect

Writes eval/runs/<run-id>/samples.json and meta.json. The samples hold the passage texts the agent saw (licensed
EDI@Energy and BNetzA text), so eval/runs/ is gitignored; only the scores from eval/score.py are committed.
"""

import json
import re
import time
from datetime import UTC, datetime
from pathlib import Path

import yaml

from src.agent import TurnEvent
from src.rag.retriever import RetrievalResult

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "eval" / "golden.yaml"
RUNS = ROOT / "eval" / "runs"

# The agent prompt tells the model to "say so plainly" when the passages don't answer the question. Such answers are
# scored 0 by answer relevancy by design, so they are flagged and left out of that metric (research note, section 5).
NOT_COVERED = re.compile(
    r"(beantworten|decken|enthalten)\b[^.]{0,60}\bnicht|nicht\s+(beantwort|abgedeckt|enthalten)|"
    r"keine\s+(Angabe|Information)|do(es)?\s+not\s+(answer|cover|contain)|not\s+covered|no\s+information",
    re.IGNORECASE,
)
CITATION = re.compile(r"\[\d+\]")


def load_golden(path: Path = GOLDEN) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def sample_from_events(item: dict, events: list[TurnEvent]) -> dict:
    results = sorted((e.artifact for e in events if isinstance(e.artifact, RetrievalResult)), key=lambda r: r.first_citation)
    response = "".join(e.text for e in events if e.kind in ("text", "stopped")).strip()
    return {
        "id": item["id"],
        "language": item["language"],
        "user_input": item["question"],
        "response": response,
        "retrieved_contexts": list(dict.fromkeys(c.text for r in results for c in r.chunks)),  # repeats count once
        "reference": item["reference"],
        "tools": [e.tool for e in events if e.kind == "tool_result"],
        "searched": bool(results),
        "searches": [r.steps.queries for r in results],  # each search_kb call's queries, to trace a miss
        "is_refusal": not CITATION.search(response) and bool(NOT_COVERED.search(response)),
    }


def collect(items: list[dict], run) -> list[dict]:
    """run(question) -> the turn's events; every question is a fresh turn without history."""
    return [sample_from_events(item, run(item["question"])) for item in items]


def main() -> None:
    from src import agent, llm, observability
    from src.config import get_settings
    from src.rag import grading, query_translation, store
    from src.rag.bm25 import BM25Index
    from src.rag.retriever import RetrievalOptions
    from src.rag.search_tool import RagContext

    s = get_settings()
    # The app's defaults: every sidebar toggle on, k from the settings (the slider starts there).
    options = RetrievalOptions(multi_query=True, use_filters=True, hybrid=True, grade=True, k=s.retrieval_k,
                               min_score=s.retrieval_min_score, min_grade=s.retrieval_min_grade)
    kb = store.open_store(s)
    bm25 = BM25Index.load(s.vectorstore_dir / "chunks.jsonl")
    rewrite = query_translation.make_rewriter(llm.get_chat_model("helper"))
    grade = grading.make_grader(llm.get_decision_model())
    copilot = agent.build_agent(llm.get_chat_model("answer"))
    usage = observability.TurnUsage()

    def run(question: str) -> list[TurnEvent]:
        context = RagContext(kb=kb, bm25=bm25, options=options, rewrite=rewrite, grade=grade, user_message=question)
        with observability.recording(usage):
            return list(agent.stream_turn(copilot, [], question, context, callbacks=[observability.UsageCallback(usage)]))

    items = load_golden()
    started = time.perf_counter()
    samples = []
    for n, item in enumerate(items, start=1):
        samples.extend(collect([item], run))
        print(f"[{n}/{len(items)}] {item['id']}: {len(samples[-1]['retrieved_contexts'])} passages, "
              f"tools {samples[-1]['tools']}")

    run_id = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    out = RUNS / run_id
    out.mkdir(parents=True, exist_ok=True)
    (out / "samples.json").write_text(json.dumps(samples, ensure_ascii=False, indent=2), encoding="utf-8")
    meta = {
        "run_id": run_id,
        "answer_model": s.answer_model, "helper_model": s.helper_model, "decision_model": s.decision_model,
        "embedding_model": s.embedding_model, "k": options.k, "multi_query": True, "filters": True, "hybrid": True,
        "grading": True, "min_score": options.min_score, "min_grade": options.min_grade,
        "pool": options.pool, "per_list": options.per_list, "per_step": options.per_step,
        "questions": len(samples), "collect_seconds": round(time.perf_counter() - started, 1),
        "collect_tokens": usage.by_model, "collect_cost_usd": usage.cost,
    }
    (out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {out} ({len(samples)} samples, collect cost ${usage.cost or 0:.4f})")


if __name__ == "__main__":
    main()
