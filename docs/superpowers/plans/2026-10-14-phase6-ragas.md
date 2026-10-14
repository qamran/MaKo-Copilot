# Phase 6.1: RAGAs Evaluation — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Measure answer quality instead of spot-checking it. Run the real agent on the 15 golden questions (`eval/golden.yaml`) and score the answers with RAGAs. Commit the scores with a clear write-up: method, results, interpretation and limitations.

**Architecture: two steps in two environments.**
- **Collect** (`eval/collect.py`, app environment) runs the real agent per question, with the same retrieval options as the app defaults. It saves question, answer, the passage texts the agent saw, reference, tools and cost to `eval/runs/<run-id>/samples.json`. That file is **gitignored**, because passages are licensed EDI@Energy/BNetzA text.
- **Score** (`eval/score.py`, isolated uv project `eval/pyproject.toml`) runs the RAGAs 0.4.3 collections metrics:
  - faithfulness;
  - answer relevancy;
  - context precision (with reference);
  - context recall.

  The judge is `anthropic/claude-sonnet-5.5` via OpenRouter; embeddings are the local e5. It writes `eval/results/<run-id>.json` (scores only, no passages) and a Markdown report.
- **Why isolated:** adding ragas to the main lock downgrades `openai` 3.29 → 3.3 for the app ([research](../../research/2026-10-14-ragas-api.md) §4). A separate uv project keeps the app's dependencies untouched and is reproducible through its own `eval/uv.lock`.
- **Pure helpers** (`eval/report.py`: aggregation, Markdown rendering) import nothing from ragas, so the main offline suite tests them.

**Tech Stack:**
- `ragas==0.4.3` with `langchain-community>=0.4,<0.4.2`; the newer 0.4.2 breaks `import ragas`.
- `openai` `AsyncOpenAI` on OpenRouter.
- `sentence-transformers` for e5.
- uv projects.

**Spec / sources:**
- [research note](../../research/2026-10-14-ragas-api.md) (API, pitfalls, cost);
- dev-plan Decisions › RAGAs judge;
- task-description (hard optional "evaluation of your RAG system").

## Global Constraints

- All model calls go through OpenRouter.
  - Judge: `anthropic/claude-sonnet-5.5`. A live probe (2026-10-14) confirmed that it accepts `response_format=json_object` with `temperature=0.01, top_p=0.1`.
  - Answer model: the app default (`ANSWER_MODEL`).
- **No licensed text in git:** samples (passages and answers that quote them) stay in gitignored `eval/runs/`. Committed results hold ids, scores, numbers and our own question text only.
- **`RAGAS_DO_NOT_TRACK=true`** is set before ragas is imported. Use one disk-cache folder per judge model, under gitignored `data/eval_cache/`.
- **Collections API only** (`ragas.metrics.collections`, `llm_factory`, `ascore`). No deprecated `evaluate()` or `LangchainLLMWrapper`.
- **German prompt adaptation** (`prompt.adapt("german", llm)`) for every metric prompt.
- **Answer relevancy** leaves out refusal or "not covered" answers, which score 0 by design (research §5).
- **Cost guard:** collect ≈ 15 × $0.001; score ≈ 15 × (6 + k) Sonnet calls. Expect **$0.30–1.00** per full run, and print the measured cost.
- `src/` never imports ragas, and the app's `pyproject.toml`/`uv.lock` do not change.

## Review Focus

1. **A passage with licensed text sneaking into a committed file.** `results/*.json`, the report and the docs must hold no `retrieved_contexts` or answer text. Pinned in Task 3 (report test) and Task 4 (a check on the written files).
2. **A sample where the agent did not search** (tool-only answer) or found nothing. Faithfulness and the context metrics get empty contexts. The sample must be marked and reported, not crash the run or skew the averages silently. Pinned in Task 2/3.
3. **A judge call that fails or never parses** (rate limit, timeout). The metric for that sample is recorded as missing (`null`) with the error type, and the run continues. Pinned in Task 4.
4. **Re-running with the same judge** hits the disk cache (no cost). **A different judge** must not reuse the cache. Pinned by the per-model cache folder (Task 4).

---

### Task 1: Isolated eval project (#34)

**Files:** `eval/pyproject.toml`, `eval/uv.lock`, `eval/__init__.py`, `.gitignore`, `tests/test_eval_setup.py`

- [ ] **Step 1:** Write the failing test, `tests/test_eval_setup.py`:
  - `eval/pyproject.toml` pins `ragas==0.4.3` and `langchain-community>=0.4,<0.4.2`;
  - the main `pyproject.toml` and `uv.lock` contain no `ragas`;
  - `.gitignore` covers `eval/runs/`, `eval/.venv/` and `data/eval_cache/`.

  Run it; expect FAIL.
- [ ] **Step 2:** Create `eval/pyproject.toml`:
  - a non-package project `mako-copilot-eval`, Python `>=3.12,<3.13`;
  - deps: `ragas==0.4.3`, `langchain-community>=0.4,<0.4.2`, `sentence-transformers>=6.1.0`, `pydantic-settings`, `pyyaml`, `openai`.

  Then `uv lock --project eval`; `uv sync --project eval`; `uv run --project eval python -c "import ragas; from ragas.metrics.collections import Faithfulness"`. Add the `.gitignore` entries. Run the test; expect PASS.
- [ ] **Step 3:** Commit `build(eval): isolated uv project for RAGAs (ragas 0.4.3) (#34)`.

### Task 2: Collect samples from the real agent (#34)

**Files:** `eval/collect.py`, `tests/test_eval_collect.py`

**Interfaces:**
- `load_golden(path) -> list[dict]`
- `sample_from_events(item, events) -> dict`, with keys `id, language, user_input, response, retrieved_contexts, reference, tools, searched, is_refusal`
- `collect(items, run) -> list[dict]`, where `run(question) -> list[TurnEvent]`
- `main()` writes `eval/runs/<run-id>/samples.json` and `meta.json` (answer model, k, options, cost, timestamp)

`retrieved_contexts` are the chunk texts of every `search_kb` `RetrievalResult` in the turn, in citation order. `is_refusal` is true when no passage was used and the answer says the passages don't cover it. It is detected by the answer text matching the agent prompt's "not covered" wording; keep the regex in one constant.

- [ ] **Step 1:** Failing offline tests:
  - `sample_from_events` with fake `TurnEvent`s (a search artifact with two chunks, a `validate_id` record, and text);
  - a turn without search sets `searched=False` and empty contexts;
  - `load_golden` reads the real file (15 items).
- [ ] **Step 2:** Implement. `main()` builds the real agent and `RagContext` exactly like `app.py`: the `RetrievalOptions` defaults from `config`, multi-query, filters, hybrid and grading on, `k=6`, and `user_message=question`. It runs each question in a fresh turn (no history) and collects usage with `observability.UsageCallback`. Run the tests; expect PASS.
- [ ] **Step 3:** Commit `feat(eval): collect samples from the real agent (#34)`.

### Task 3: Report helpers (#34)

**Files:** `eval/report.py`, `tests/test_eval_report.py`

**Interfaces:**
- `METRICS = ("faithfulness", "answer_relevancy", "context_precision", "context_recall")`
- `aggregate(rows) -> dict`: mean, n and missing per metric, overall and per language; NaN/None count as missing
- `render_markdown(rows, meta, summary) -> str`: summary table, per-question table (id, language, metric scores, flags), meta (models, k, date, cost)
- `public_rows(rows) -> list[dict]`: strips everything except id, language, scores, flags and error types

- [ ] **Step 1:** Failing tests:
  - the aggregation handles missing values and the per-language split;
  - `public_rows` drops `user_input`, `response` and `retrieved_contexts`;
  - the Markdown holds no passage text from the input.
- [ ] **Step 2:** Implement; run the tests; expect PASS.
- [ ] **Step 3:** Commit `feat(eval): aggregation and Markdown report without passage texts (#34)`.

### Task 4: Score with RAGAs and the Sonnet judge (#34)

**Files:** `eval/score.py`

- [ ] **Step 1:** Implement following the research sketch:
  - `RAGAS_DO_NOT_TRACK` set first;
  - `AsyncOpenAI(base_url=OpenRouter, timeout=90, max_retries=3)`;
  - `llm_factory(JUDGE, client=…, max_tokens=4096, max_retries=1, cache=DiskCacheBackend(data/eval_cache/<slug>))`;
  - `E5RagasEmbeddings` (query prefix both sides);
  - German `adapt` for every prompt;
  - a semaphore of 3;
  - per-metric `try/except` storing `None` plus `error_type`;
  - answer relevancy skipped for `is_refusal`; context metrics skipped when `searched=False`.

  It reads `--run eval/runs/<id>` and writes `eval/results/<id>.json` (public rows + summary + meta) and `eval/results/<id>.md`. It prints the judge cost from OpenRouter usage (`usage` on responses, summed via a small `AsyncOpenAI` event hook or by wrapping `client.chat.completions.create`).
- [ ] **Step 2:** Smoke run on 2 samples (`--limit 2`) to check parsing, cache and cost. Then the full run.
- [ ] **Step 3:** Run a check that `eval/results/*` hold no passage text: compare every committed string against `samples.json` contexts, require no 40-character overlap, and keep this as a small assertion in `score.py` before writing.
- [ ] **Step 4:** Commit `feat(eval): RAGAs scoring with Sonnet 5.5 as judge; first results (#34)`.

### Task 5: Documentation (#34)

**Files:** `docs/evaluation.md`, `README.md`, `docs/reflection.md`, `dev-plan.md`

- [ ] `docs/evaluation.md` covers:
  - what is measured, with each metric explained in plain words and what a low score means;
  - the question set and how the references were verified;
  - the judge choice and why;
  - the two-environment setup and why;
  - results (summary + per question);
  - interpretation, including the weakest questions and why;
  - limitations: 15 questions, one judge, e5 compression, German adaptation, and that the judge is an LLM;
  - cost;
  - how to reproduce (exact commands).
- [ ] **README:** a short "Evaluation" section with the headline scores and a link; a requirement-map row for *Hard:* RAG evaluation.
- [ ] **Reflection §1/§5:** "measured" with the real numbers, and what they say.
- [ ] **dev-plan:**
  - tick 6.1;
  - Decisions: isolated eval env, metrics and exclusions;
  - Status and Next steps.
- [ ] `uv run pytest -q` and `tests/test_docs.py`; commit `docs: RAGAs evaluation method and results (#34)` with `Closes #34`.

### Task 6: Review

A fresh reviewer on the most capable model checks the RAGAs commits against this plan's Review Focus. Fix Critical and Important findings test-first; ledger the Minor ones.
