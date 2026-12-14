"""Step 2 of the RAGAs evaluation: score collected samples with ragas 0.4.3 and a Claude Sonnet 5.5 judge.

Runs in the isolated eval environment (eval/pyproject.toml), from the repository root:

    uv run --project eval python -m eval.score --run eval/runs/<run-id> [--limit N]

Writes eval/results/<run-id>.json (scores, flags, meta) and eval/results/<run-id>.md. Both are committed, so they hold
no answers and no passages (checked before writing). API and pitfalls: docs/research/2026-10-14-1439-ragas-api.md.
"""

import os

os.environ.setdefault("RAGAS_DO_NOT_TRACK", "true")  # before ragas is imported: its opt-out is cached on first use

import argparse  # noqa: E402
import asyncio  # noqa: E402
import json  # noqa: E402
import math  # noqa: E402
import time  # noqa: E402
from pathlib import Path  # noqa: E402

from openai import AsyncOpenAI  # noqa: E402
from ragas.cache import DiskCacheBackend  # noqa: E402
from ragas.embeddings.base import BaseRagasEmbedding  # noqa: E402
from ragas.llms import llm_factory  # noqa: E402
from ragas.metrics.collections import (  # noqa: E402
    AnswerRelevancy,
    ContextPrecisionWithReference,
    ContextRecall,
    Faithfulness,
)

from eval.report import (  # noqa: E402
    aggregate,
    assert_no_passage_text,
    dedupe,
    expected_judge_calls,
    public_rows,
    render_markdown,
    strip_disclaimer,
)
from src.config import get_settings  # noqa: E402
from src.observability import price_for  # noqa: E402
from src.rag.embeddings import make_embeddings  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "eval" / "results"
JUDGE = "anthropic/claude-sonnet-5.5"  # dev-plan Decisions › RAGAs judge: another model family than the answer model
OPENROUTER = "https://openrouter.ai/api/v1"
CONCURRENCY = 3  # keep OpenRouter bursts small


class QueryRagasEmbeddings(BaseRagasEmbedding):
    """The app's own embedding model for answer relevancy. That metric compares the question with questions generated
    from the answer, so both sides are embedded as queries (e5's 'query: ' prefix, Qwen's query instruction)."""

    def __init__(self, embeddings):
        super().__init__(cache=None)
        self._embeddings = embeddings

    def embed_text(self, text: str, **kwargs) -> list[float]:
        return self._embeddings.embed_query(text)

    async def aembed_text(self, text: str, **kwargs) -> list[float]:
        return await asyncio.to_thread(self._embeddings.embed_query, text)


class CostMeter:
    """Counts the judge's tokens by wrapping the client's create(); cache hits make no call and cost nothing."""

    def __init__(self, client: AsyncOpenAI, model: str):
        self.model, self.calls, self.input_tokens, self.output_tokens = model, 0, 0, 0
        original = client.chat.completions.create

        async def create(*args, **kwargs):
            response = await original(*args, **kwargs)
            self.calls += 1
            usage = getattr(response, "usage", None)
            if usage is not None:
                self.input_tokens += usage.prompt_tokens or 0
                self.output_tokens += usage.completion_tokens or 0
            return response

        client.chat.completions.create = create

    @property
    def cost(self) -> float | None:
        price = price_for(self.model)
        return None if price is None else (self.input_tokens * price[0] + self.output_tokens * price[1]) / 1e6


async def adapt_to_german(metrics, llm) -> None:
    """Translate the few-shot examples of every metric prompt (one-off, cached); instructions stay English."""
    faithfulness, *others = metrics
    faithfulness.statement_generator_prompt = await faithfulness.statement_generator_prompt.adapt("german", llm)
    faithfulness.nli_statement_prompt = await faithfulness.nli_statement_prompt.adapt("german", llm)
    for metric in others:
        metric.prompt = await metric.prompt.adapt("german", llm)


async def score_sample(sample: dict, faith, relevancy, precision, recall, gate: asyncio.Semaphore) -> dict:
    """One sample, all four metrics. A failing metric is recorded as missing with its error type; the run goes on."""
    row = {**sample, "errors": {}}
    contexts = dedupe(sample["retrieved_contexts"])  # earlier runs kept passages repeated across searches
    response = strip_disclaimer(sample["response"])  # the mandatory disclaimer is not a claim about the passages
    jobs = {
        # No passages (no search): faithfulness has nothing to check against, and the context metrics are undefined.
        "faithfulness": (lambda: faith.ascore(user_input=sample["user_input"], response=response,
                                              retrieved_contexts=contexts)) if contexts else None,
        # "Not covered" answers score 0 here by design (ragas treats them as noncommittal), so they are left out.
        "answer_relevancy": (lambda: relevancy.ascore(user_input=sample["user_input"], response=response))
        if not sample["is_refusal"] else None,
        "context_precision": (lambda: precision.ascore(user_input=sample["user_input"], reference=sample["reference"],
                                                       retrieved_contexts=contexts)) if contexts else None,
        "context_recall": (lambda: recall.ascore(user_input=sample["user_input"], reference=sample["reference"],
                                                 retrieved_contexts=contexts)) if contexts else None,
    }
    async with gate:
        for metric, job in jobs.items():
            if job is None:
                row[metric] = None
                continue
            try:
                value = float((await job()).value)
                row[metric] = None if math.isnan(value) else value
                if row[metric] is None:
                    row["errors"][metric] = "nan"
            except Exception as error:  # rate limit, timeout or an answer the judge could not parse
                row[metric] = None
                row["errors"][metric] = type(error).__name__
    return row


async def main(run_dir: Path, limit: int | None) -> None:
    samples = json.loads((run_dir / "samples.json").read_text(encoding="utf-8"))[:limit]
    for sample in samples:
        sample["retrieved_contexts"] = dedupe(sample["retrieved_contexts"])
    meta = json.loads((run_dir / "meta.json").read_text(encoding="utf-8"))
    s = get_settings()

    client = AsyncOpenAI(base_url=OPENROUTER, api_key=s.openrouter_api_key.get_secret_value(), timeout=90, max_retries=3)
    meter = CostMeter(client, JUDGE)
    # One cache folder per judge model: ragas' cache key leaves the model out (research note, section 7).
    cache = DiskCacheBackend(cache_dir=str(ROOT / "data" / "eval_cache" / JUDGE.replace("/", "_")))
    llm = llm_factory(JUDGE, client=client, max_tokens=4096, max_retries=1, cache=cache)
    embeddings = QueryRagasEmbeddings(make_embeddings(s))

    faith, relevancy = Faithfulness(llm=llm), AnswerRelevancy(llm=llm, embeddings=embeddings)
    precision, recall = ContextPrecisionWithReference(llm=llm), ContextRecall(llm=llm)
    try:
        await adapt_to_german((faith, relevancy, precision, recall), llm)
        prompt_language = "german (few-shot examples)"
    except Exception as error:  # a failed adaptation must not stop the run; the English prompts still work
        prompt_language = f"english (adaptation failed: {type(error).__name__})"

    started = time.perf_counter()
    gate = asyncio.Semaphore(CONCURRENCY)
    rows = await asyncio.gather(*(score_sample(x, faith, relevancy, precision, recall, gate) for x in samples))

    # Spend accumulates across invocations for the same run: a re-score that hits the cache costs nothing new.
    suffix = f"-first{limit}" if limit else ""
    previous_path = RESULTS / f"{meta['run_id']}{suffix}.json"
    previous = json.loads(previous_path.read_text(encoding="utf-8"))["meta"] if previous_path.exists() else {}
    calls = previous.get("judge_calls", 0) + meter.calls
    cost = (previous.get("judge_cost_usd") or 0) + (meter.cost or 0)
    meta = {**meta, "judge_model": JUDGE, "judge_calls": calls, "judge_cost_usd": round(cost, 4),
            "judge_calls_this_invocation": meter.calls, "judge_cost_this_invocation_usd": meter.cost, "scored": len(rows),
            "score_seconds": round(time.perf_counter() - started, 1), "ragas_prompt_language": prompt_language}
    # The meter only sees calls that missed the judge cache; a cold run makes about expected_judge_calls (review I1).
    expected = expected_judge_calls(samples)
    meta["judge_calls_expected_cold"] = expected
    # Extrapolate only from a fair share of uncached calls: a few long calls would overstate it.
    reliable = cost and calls >= expected / 4
    meta["judge_cost_cold_estimate_usd"] = round(cost * expected / calls, 2) if reliable else None
    summary = aggregate(rows)
    payload = json.dumps({"meta": meta, "summary": summary, "rows": public_rows(rows)}, ensure_ascii=False, indent=2)
    report = render_markdown(rows, meta, summary)
    assert_no_passage_text(payload, samples)
    assert_no_passage_text(report, samples)

    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / f"{meta['run_id']}{suffix}.json").write_text(payload, encoding="utf-8")
    (RESULTS / f"{meta['run_id']}{suffix}.md").write_text(report, encoding="utf-8")
    print(report)
    print(f"judge: {meter.calls} calls, {meter.input_tokens:,} in / {meter.output_tokens:,} out tokens, "
          f"${meter.cost or 0:.3f}")


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # the Windows console (cp1252) cannot print "≈"
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, required=True, help="eval/runs/<run-id> written by eval.collect")
    parser.add_argument("--limit", type=int, default=None, help="score only the first N samples (smoke test)")
    args = parser.parse_args()
    asyncio.run(main(args.run, args.limit))
