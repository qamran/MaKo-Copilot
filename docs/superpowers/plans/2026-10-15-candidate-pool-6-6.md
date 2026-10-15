# 6.6 Candidate Pool Keeps Each List's Top Hits (#51): Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Win back recall 1.00 lost in #49. A passage at the top of one retrieval list must reach Jev even when the RRF fusion ranks it below the 15-candidate cut.

**Architecture:** In `src/rag/retriever.py` `search()`, with grading on, the candidates are:
1. the RRF top `pool_size`;
2. plus every chunk in the top `per_list` (default 3) of any single list (vector or BM25, per query) that is not already in, in RRF order;
3. never more than `MAX_POOL` (32).

Without grading, nothing changes. `eval/collect.py` adds `searches` (one query list per `search_kb` call) to every sample.

**Tech Stack:** as before; no new dependencies.

**Spec:** issue #51; `docs/evaluation.md` › Reranking and split words; dev-plan Decisions › "Ranking details (6.5)".

## Global Constraints

- Every commit references `(#51)`; the finishing commit ends with `Closes #51` and ticks 6.6 in `dev-plan.md`. Push both repos after each commit.
- One RAGAs try. If recall stays below 1.00, document it and close; no further tuning.
- `_fused` returns `(pool: dict[str, ScoredChunk], lists: list[list[str]])`, and `_ranked(hits, depth)` fuses them (from #49's final-review fix). Reuse both.

## Review Focus

1. **Every list contributes three, and the lists overlap little** (4 queries × 2 methods = 24 extras). The candidates are cut to 32 by RRF order, so the Jev request never fails. Pinned in Task 1.
2. **`per_list = 0`** gives exactly the #49 pool. Pinned in Task 1.
3. **A Jev error** still falls back to the fusion without grading (2 × k), whatever the pool held. Covered by the existing `test_grader_error_fuses_at_todays_depth_not_the_pool_depth`.
4. **Samples from turns without a search** get `searches == []`. Pinned in Task 2.

---

### Task 1: Top hits of each list join the candidates

**Files:** Modify `src/rag/retriever.py`. Test `tests/test_retriever.py`.

- [ ] **Step 1: Failing tests** (append to `tests/test_retriever.py`; `RankedStore`, `PLAIN`, `by_text` already exist there)

```python
def test_a_top_hit_of_one_list_is_graded_even_outside_the_rrf_pool():
    """#51: a BM25 rank-3 passage lost to chunks that every rewritten query finds."""
    store = RankedStore({"q1": ["f1", "f2", "X", "f3"], "q2": ["f1", "f2", "f3", "f4"]})
    seen = []

    def grade(q, chunks):
        seen.append([c.text for c in chunks])
        return [3.0 if c.text == "X" else 1.0 for c in chunks]

    opts = replace(PLAIN, multi_query=True, hybrid=False, grade=True, k=2, pool=2, per_list=3)
    result = search("q1", store, store, Filters(), opts, rewrite=lambda q: ["q2"], grade=grade)
    assert seen == [["f1", "f2", "X", "f3"]]  # RRF top 2, then the other top-3 hits in RRF order
    assert result.chunks[0].text == "X"
    assert result.steps.candidates == 4


def test_per_list_zero_keeps_the_plain_rrf_pool():
    store = RankedStore({"q1": ["f1", "f2", "X", "f3"], "q2": ["f1", "f2", "f3", "f4"]})
    seen = []
    opts = replace(PLAIN, multi_query=True, hybrid=False, grade=True, k=2, pool=2, per_list=0)
    search("q1", store, store, Filters(), opts, rewrite=lambda q: ["q2"],
           grade=lambda q, chunks: seen.append(len(chunks)) or [1.0] * len(chunks))
    assert seen == [2]


def test_list_top_hits_never_push_the_pool_past_jev_limit():
    from src.rag.retriever import MAX_POOL

    store = RankedStore({f"q{n}": [f"{n}-{i}" for i in range(40)] for n in range(4)})
    seen = []
    opts = replace(PLAIN, multi_query=True, hybrid=False, grade=True, k=6, pool=15, per_list=10)
    search("q0", store, store, Filters(), opts, rewrite=lambda q: ["q1", "q2", "q3"],
           grade=lambda q, chunks: seen.append(len(chunks)) or [1.0] * len(chunks))
    assert seen == [MAX_POOL]
```

- [ ] **Step 2: Run them.** `uv run pytest tests/test_retriever.py -q`. Expected: FAIL, because `per_list` is an unexpected keyword.

- [ ] **Step 3: Implement.**
  - Add `per_list: int = 3  # top hits of every single list that join the candidates; 0 = RRF pool only` to `RetrievalOptions`, after `pool`.
  - Add this function after `_ranked`:

```python
def _candidates(ranked: list[ScoredChunk], lists: list[list[str]], pool_size: int, per_list: int) -> list[ScoredChunk]:
    """The RRF top pool_size, plus each list's top per_list hits that fusion ranked lower: a passage only BM25 finds
    can be outvoted by chunks that every rewritten query finds (#51). Never more than Jev grades in one request."""
    strong = {chunk_id for ids in lists for chunk_id in ids[:per_list]}
    extra = [c for c in ranked[pool_size:] if _chunk_id(c) in strong]
    return (ranked[:pool_size] + extra)[:MAX_POOL]
```

  - In `search`, replace `candidates = ranked[:pool_size]` with `candidates = _candidates(ranked, hits[1], pool_size, options.per_list)`.

- [ ] **Step 4: Run the suite.** `uv run pytest -q`. Expected: all pass.

- [ ] **Step 5: Commit and push.** `feat(rag): each retrieval list's top 3 hits join the Jev candidates (#51)`.

### Task 2: Samples record the search queries; collect meta records per_list

**Files:** Modify `eval/collect.py` (`sample_from_events`, `meta`). Test `tests/test_eval_collect.py`.

- [ ] **Step 1: Failing test**

```python
def test_sample_records_each_search_queries():
    first = result(1, "Passage A")
    first.steps.queries = ["Frist?", "Frist Werktag"]
    events = [TurnEvent("tool_result", tool="search_kb", artifact=first), TurnEvent("text", text="Antwort [1].")]
    assert sample_from_events(ITEM, events)["searches"] == [["Frist?", "Frist Werktag"]]
    assert sample_from_events(ITEM, [TurnEvent("text", text="Hallo.")])["searches"] == []
```

- [ ] **Step 2: Run it.** Expected: KeyError `searches`.
- [ ] **Step 3: Implement.** Add `"searches": [r.steps.queries for r in results],` after `"searched"` in `sample_from_events`, and `"per_list": options.per_list,` next to `"pool"` in `meta`.
- [ ] **Step 4: Run the suite.**
- [ ] **Step 5: Commit and push.** `feat(eval): samples record each search's queries; meta records per_list (#51)`.

### Task 3: Verify and document

- [ ] **Retrieval check:** `uv run python -m eval.check_retrieval "By when must the previous metering point operator send its device takeover offer (Geräteübernahmeangebot)?"`, then with no argument (the two #49 questions). Expected: `wim-teil1.pdf:00143` is in the pool, and the #49 checks still put `00061` and `00043` first.
- [ ] **Live tests:** `uv run pytest -m live -q`. Expected: 51 passed.
- [ ] **RAGAs** (one try): `uv run python -m eval.collect`, then `uv run --project eval python -m eval.score --run eval/runs/<id>`. Success: recall 1.00 and precision > 0.71.
- [ ] **Docs:**
  - `docs/evaluation.md`: a new column and a short section.
  - README: the table row, and the pipeline step 4 wording.
  - `docs/reflection.md` section 1.
  - `dev-plan.md`: tick 6.6, add the results to Decisions, remove the idea from Later, update the status line and Next steps.
- [ ] **Final review:** a fresh reviewer on the range; fix Important findings test-first; commit with `Closes #51`.
