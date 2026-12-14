# Default Settings

> Which settings the MaKo Copilot uses by default, the normal user experience, and why. There is no developer mode: everyone sees the same sidebar, with the answer model, four retrieval switches, the number of passages per search and the number of searches per question. Everything else (temperature, timeouts, thresholds, the embedding provider, prices) lives in code or in `.env` and is never shown. Issue [#58](https://github.com/qamran/MaKo-Copilot/issues/58).
>
> **Last updated:** 2026-10-19 · Values checked against the code by script on that date.

The script imported `src.config`, `src.llm`, `src.agent`, `src.observability`, `src/rag/*` and `src/security/*`, built the clients without calling them, and read the sidebar widgets from `app.py`. The `.env` on that date set only `OPENROUTER_API_KEY`, so every value below is the code default. The reasons come from the Decisions table in [dev-plan.md](../dev-plan.md).

## Main calls (the answer)

| Setting | Default | Where | Why |
|---|---|---|---|
| Answer model | `openai/gpt-6-luna` | `Settings.answer_model` in `src/config.py` | Cheap ($0.10 / $0.50 per 1M tokens, about $0.0005 per ID-check question) and verified with German tool calls (D2). The first choice, `anthropic/claude-haiku-5.5`, is blocked by the course key's guardrail |
| Fallback answer model | `anthropic/claude-haiku-4.5` | `Settings.answer_fallback_model` | Another provider family, so one provider's outage or guardrail change does not hit both; about $0.009 per question; verified with the course key by a live test (7.10, #55). See [Fallback order](#fallback-order) |
| Agent | one `create_agent` with 4 tools: `search_kb`, `validate_id`, `calc_deadline`, `explain_edifact` | `TOOLS` in `src/agent.py` | Least code that fits the budget (Agent architecture, option A) |
| Step limit | 40 | `MAX_STEPS` in `src/agent.py` (LangGraph `recursion_limit`) | Caps agent loops and their cost (Risks › cost blow-up). A search takes about 3 steps, so 40 covers the highest search limit (8, which needs 29–31) with room to spare. When it is hit, the answer ends with "Stopped: the agent hit its step limit…" and the log records `stopped` |
| Temperature | 0.2 | `get_chat_model()` in `src/llm.py` | Same value for helper and answer model; no reason is recorded in the Decisions |
| Request timeout | 60 seconds | `get_chat_model()` | A slow call ends with a friendly error instead of hanging |
| Retries | 2 | `get_chat_model()` | Retries by the OpenAI client within one call; no reason beyond that is recorded |
| Streaming usage | on (`stream_usage=True`) | `get_chat_model()` | Token counts arrive with the stream, so each answer can show its tokens and cost |
| Gateway | `https://openrouter.ai/api/v1`, header `X-Title: MaKo Copilot` | `OPENROUTER_BASE_URL` in `src/llm.py` | Course requirement: every call goes through OpenRouter |

### Fallback order

`answer_models_with_fallback()` in `src/config.py` puts the selected model first and one backup after it:

| Selected in the sidebar | Tried next |
|---|---|
| `openai/gpt-6-luna` | `anthropic/claude-haiku-4.5` |
| `anthropic/claude-haiku-4.5` | `openai/gpt-6-luna` (the fallback cannot back itself up, so the default takes its place) |
| `anthropic/claude-sonnet-5.5` | `anthropic/claude-haiku-4.5` |

The backup is tried only when the first model is blocked, withdrawn or unknown (OpenRouter 403, 404, or 400 for an unknown model), and only before any text or tool call was streamed, so nothing runs twice. Rate limits, timeouts, credit errors and server errors are not retried: they would fail the same way or cost twice (Decisions › Fallback answer model).

## User choices in the sidebar

Everyone sees and can change these.

| Setting | Default | Where | Options |
|---|---|---|---|
| Answer model | `openai/gpt-6-luna` | `st.selectbox("Answer model", …)` in `app.py`, filled by `answer_model_choices()` | `openai/gpt-6-luna`, `anthropic/claude-haiku-4.5`, `anthropic/claude-sonnet-5.5` (`ANSWER_MODELS` in `src/config.py`). Only the answer model can be switched: the helper model and Jev stay fixed because their prompts and thresholds were tuned for them (6.3) |
| Query rewriting (multi-query) | on | `st.toggle(…, value=True)` | on, off |
| Metadata filters | on | `st.toggle(…, value=True)` | on, off |
| Hybrid search (BM25 + vector) | on | `st.toggle(…, value=True)` | on, off |
| Relevance grading (Jev) | on | `st.toggle(…, value=True)` | on, off |
| Passages per search (k) | 6 | `st.slider(…, min_value=3, max_value=12, value=6)` | 3 to 12 |
| Searches per question | 4 | `st.slider(…, min_value=1, max_value=8, value=MAX_SEARCHES)`; `MAX_SEARCHES` in `src/agent.py` | 1 to 8. After this many `search_kb` calls, further searches are blocked (`ToolCallLimitMiddleware`, `exit_behavior="continue"`) and the model answers from the passages it has, saying a broad list may be incomplete. Answered turns in `logs/turns.jsonl` used at most 3 searches; "Welche Prüfidentifikatoren gibt es für UTILMD" used 6 and hit the old step limit of 12 (2026-10-19) |
| Show prompt inspector | off | `st.toggle("Show prompt inspector", key="prompt_inspector")` in `app.py`; `PromptTrace` in `src/observability.py` | on, off. When on, every answer (earlier ones too) gets **Prompt and response (N model calls)**: per chat-model call, the messages exactly as sent (system prompt, history, question, tool results with passages) and the reply (text or tool calls, tokens, finish reason, duration). Answer-model and helper (query rewriting) calls are shown; Jev is a classifier, not a chat call. Off by default so the clerk's screen stays clean and the system prompt isn't shown to every user. Kept in the session only: never in `logs/` or the export, because tool results quote licensed passages (D0) (#63) |
| New conversation | — | `st.button("New conversation", key="new_conversation")` under **Export**, once there is a conversation; `new_conversation()` in `app.py` | Starts over without a page reload: clears the chat history (the agent gets no earlier turns), the session's token and cost totals and any pending example, and starts a new session id in `logs/turns.jsonl`. Keeps every sidebar setting and the rate limiter, so the button is no way around the 20-messages-per-5-minutes limit (a page reload still resets it) (#64) |
| Example prompts | none selected | `examples.EXAMPLES` | One button per example; a click sends the example through the same path as typed input (7.5) |

All four switches are on by default because together they are the advanced-RAG pipeline that the evaluation measured (see [evaluation.md](evaluation.md)). Turning one off shows its effect in the RAG-steps panel.

### The four retrieval switches

Each switch turns one stage of a `search_kb` call on or off. They act inside every search, so they change *which* passages come back, not *how many* (that is `k`) or *how often* the agent searches (that is the search limit; see [Passages per search vs. searches per question](#passages-per-search-vs-searches-per-question)). The concepts are explained in [core-concepts.md](core-concepts.md) §5–§8; the code path is in [code-walkthrough.md](code-walkthrough.md) (the `search()` pipeline).

| Switch | When on | When off | What **RAG steps** shows | Cost when on |
|---|---|---|---|---|
| **Query rewriting (multi-query)** | The helper model (`openai/gpt-6-luna`) writes 3 German queries: abbreviations expanded, formal terms, a broader step-back query. They are searched together with the question (at most 4 queries, `MAX_QUERIES`) | Only the question as typed is searched | "queries:" lists 4 queries when on, 1 when off | 1 helper call per search, plus 3 more embedding calls and BM25 searches |
| **Metadata filters** | The filters the agent filled in its `search_kb` call (`message_type`, `doc_type`, `format_version`) narrow both vector search (Chroma `where`) and BM25 | The search covers the whole knowledge base. The agent may still fill filters (visible in the **Tool calls** card's input), but they are ignored | "filters: {…}" when on and filled; "filters: none" when off or when the agent set none | none |
| **Hybrid search (BM25 + vector)** | Vector search and BM25 keyword search run for every query; reciprocal rank fusion merges the lists | Vector search only | "BM25: N" when on, "BM25: off" when off. In **Fundstellen**, a passage only BM25 found shows "BM25 only" | none (BM25 runs locally) |
| **Relevance grading (Jev)** | Jev grades up to 32 candidates (the RRF top 15 plus each list's top 3) from 0 to 3 in one request; passages below 0.9 are dropped and the rest sorted by grade | The fusion order decides; nothing is dropped except vector hits under the cosine floor (0.5). Each list is fetched 12 deep (2 × `k`) instead of 30 | "Jev graded N candidates · below threshold · kept by grade · RRF ranks" when on; no grade line when off. **Fundstellen** shows "grade 2.98" per passage when on | 1 Jev request per search |

Each switch and both sliders have a tooltip (the circled question mark next to the label) with a one-line version of this table.

All four are on by default: together they are the pipeline the RAGAs evaluation measured ([evaluation.md](evaluation.md)). There are no RAGAs runs with a switch off; the examples below are single searches.

#### Example: one question, each switch off in turn: the search alone (live, 2026-10-19)

"What does APERAK error code Z29 mean?" through the real `search()` (Qwen embeddings, Jev, `k` = 6), with the filters the agent sets for it (`message_type=APERAK`, `doc_type=ahb`). "Z29 in text" counts the returned passages that contain the code.

| Setting | Queries | Z29 in text | Top passage | What changed |
|---|---|---|---|---|
| All on | 4 | 4 of 6 | AHB p. 41, "4.3 Fehlercodes in ERC" (grade 2.98) | Baseline. Two passages without Z29 (p. 4, p. 35) were kept with grades 1.33 and 1.27 |
| Query rewriting off | 1 | 5 of 6 | same | No loss here: "Z29" and "APERAK" are the same in English and German. Rewriting matters for abbreviations and everyday words ("LFW bis wann?"). Fastest run (2.1 s vs 7–10 s) |
| Metadata filters off | 4 | 5 of 6 | MIG p. 14, "Segmentlayout" (grade 2.99, BM25 only) | A passage from another document type (the MIG, not the AHB) came first. Useful here, but without filters a question about one message type can also pull in passages about another |
| Hybrid search off | 4 | 3 of 6 | AHB p. 41 (grade 2.98) | AHB p. 12 "2.1.2.2" (contains Z29) dropped out: BM25 ranks it high by the exact code (with rewriting off, only BM25 found it), vector search alone does not. Three passages from the error-code chapter without Z29 (p. 34, 38, 39) took the free places |
| Relevance grading off | 4 | 3 of 6 | AHB p. 50, "5 Änderungshistorie" (no grade) | Two change-history pages (p. 50, p. 55) and the title page (p. 3) entered the top 6; the fusion order cannot tell that they don't answer the question |

The times (2.1–10.5 s) mostly reflect OpenRouter embedding latency, which varies between runs, so only the gap for query rewriting (1 query instead of 4) is a real saving.

#### End to end: what the model received and answered (live, 2026-10-19)

The same question through the **full agent** (answer model `openai/gpt-6-luna`, `k` = 6, search limit 4), traced call by call as the prompt inspector shows it. Two runs per setting; the table shows the second, and the findings below held in both.

**What never changes:** the **system prompt** (3,005 characters, identical in all ten runs) and the agent's **first call**: 2,536 tokens in (system prompt + question), and the same reply, a `search_kb` call with `message_type=APERAK`, `doc_type=ahb` (once with a German query instead of an English one). The switches act *inside* that search, so the model never sees them; what changes is the tool result it gets in its second call (the passages in `<quelle>` blocks), and therefore the answer.

| Setting | Model calls | Call 2 input | Passages with Z29 | Cited | Answer | Time, cost |
|---|---|---|---|---|---|---|
| All on | answer → helper → answer | 4,449 tokens | 4 of 6 | [1] AHB p. 41, [3] p. 12 | Meaning ("Erforderliche Angabe für diesen Anwendungsfall fehlt") plus where the error location goes (FTX, data element 4440) | 16.7 s, $0.0013 |
| Query rewriting off | answer → answer (no helper call) | 4,617 | 5 of 6 | [2] p. 41 | Meaning; "the APERAK should identify where the omission occurs" | 8.6 s, $0.0010 |
| Metadata filters off | answer → helper → answer | 4,397 | 5 of 6, but [1] is the MIG (another guide) | [3] p. 41, [4] p. 12 | Meaning plus FTX/4440; the MIG passage was not cited | 18.3 s, $0.0014 |
| Hybrid search off | answer → helper → answer | 4,543 | **2 of 6** | [1] p. 41 only | Meaning only; no error-location detail (in both runs) | 11.3 s, $0.0012 |
| Relevance grading off | answer → helper → answer | 4,429 | 3 of 6; the change history (p. 50) is among the other three | [2] p. 41 | Meaning; the change-history page was not cited | 13.3 s, $0.0009 |

**Findings for this question:**

- **The core answer survived every single switch being off.** All ten answers gave the same meaning and cited the error-code table (AHB p. 41). Z29 is an exact code in a well-indexed table, so even a weaker search finds it.
- **The differences are in the supporting detail.** With hybrid search off, the passages that explain *where* a Z29 error is reported (p. 12, found by BM25 through the exact code) were missing, so both hybrid-off answers left that out. With all switches on, the answer added it.
- **Noise reached the model but not the answer.** Filters off put a MIG passage first; grading off brought in a change-history page. The model ignored both here; the [evaluation](evaluation.md) shows questions where such noise did get into an answer (before the reranking of 6.5).
- **Query rewriting** costs one helper call (232 tokens in, 200–350 out, mostly reasoning tokens) and time: 8.6 s without it against 11–18 s with it. For this question it added nothing, because "Z29" and "APERAK" read the same in English and German.
- **Grading** costs one Jev request per search (6,200–10,600 input tokens for the candidates in these runs); without it the turn was the cheapest.
- **Call 2's input** varies only with the passages (4,132–4,617 tokens over the ten runs); the instructions the model gets are the same.

One run per setting per round is a sample, not a measurement: the model's wording changes between runs even with the same passages. The RAGAs runs in [evaluation.md](evaluation.md) are the measurement, with all switches on.

**Found while measuring:** the helper call reported 0 tokens inside the agent. LangGraph streams every chat model of a run, and the rewriter's streamed structured-output call ended without usage, so its tokens were missing from the session cost and the inspector. The helper is now built with `disable_streaming=True` (`src/llm.py`); the second round above was measured with that fix.

#### Cases and exceptions

- **Query rewriting fails** (timeout, provider error): the search continues with the question alone, and **RAG steps** shows "⚠️ query rewriting skipped". The same as switching it off for that one search.
- **Rewrites don't count as searches.** Four queries are still one `search_kb` call toward the search limit, and still return at most `k` passages.
- **Filters only apply when the agent filled them.** With the switch on and no filter in the call, the search covers everything ("filters: none").
- **A filter that finds nothing is dropped automatically.** Zero hits with filters → the same call searches again without them ("no hits with filters, searched without them"). A *wrong* filter that still finds something (say `doc_type=mig` when the rule is in the AHB) is not dropped; the passages then come from the wrong document type. Switching filters off is the way to check this.
- **Vector search fails** (embedding provider error): the search goes on with BM25 only, even with Hybrid search off, and shows "⚠️ vector search skipped". With Hybrid search off, the line still says "BM25: off" although BM25 found the passages (a display gap, see dev-plan › Deferred review findings).
- **Jev fails**: the search falls back to the fusion order, exactly as with grading off, and shows "⚠️ grading skipped".
- **The per-step cap applies either way.** At most 2 pieces of one process-table step are kept, with or without grading.
- **"Candidates" means different things.** With grading on it is the pool Jev graded; with grading off it is the whole fused list (54 in the example above).
- **Off is not cheaper everywhere.** Only query rewriting (1 helper call and 3 embedding calls per search) and grading (1 Jev request per search) cost money; filters and BM25 run locally.
- **The switches apply to new searches only.** Earlier answers keep the passages they were given; ask again to compare (demo walkthrough step 3 does this for Hybrid search).

### Passages per search vs. searches per question

The two sliders limit different things:

| | **Passages per search** (`k`) | **Searches per question** (`max_searches`) |
|---|---|---|
| What it counts | Passages that one `search_kb` call returns to the model | `search_kb` calls the agent may make for one question |
| Who decides how many are used | The retriever: it returns *up to* `k` | The model: it decides when to search again; the slider is only a maximum |
| Default, range | 6, 3–12 | 4, 1–8 |
| Where it acts | `RetrievalOptions.k` → `search()` in `src/rag/retriever.py` | `ToolCallLimitMiddleware` (`search_cap()`) in `src/agent.py` |
| Shown in | **Fundstellen** (the passages) and **RAG steps** (one block per search) | **RAG steps** ("N searches") and **Tool calls** (one card per call) |
| Too low | The right passage can miss the cut (the deadline passage of one golden question sat at vector rank 15) | A broad question is answered from fewer passages and says the list may be incomplete |
| Too high | Longer prompts, more noise for the model to ignore | Slower answers (each search ≈ 10–20 s) and higher cost |

Together they set the most passages one answer can draw on: **searches × k**. With the defaults that is 4 × 6 = 24; at the maximum, 8 × 12 = 96.

#### Examples (live runs, 2026-10-19, default `k` = 6)

| Question | Searches per question | What happened | Fundstellen | Time, cost |
|---|---|---|---|---|
| "Welche Prüfidentifikatoren gibt es für UTILMD" | 1 | 1 search ran, the 2nd was blocked; the answer listed the codes found and said the list is not complete | 6 (1 × 6) | 25 s, $0.0021 |
| same | 4 (default) | the model stopped after 2 searches on its own; the limit was not reached | 12 (2 × 6) | 40 s, $0.0027 |
| "Welche Prüfidentifikatoren gibt es für UTILMD Anmeldungen?" | 4 | 3 searches, a complete answer | 18 (3 × 6) | 60 s, $0.0043 |
| "Welche Prüfidentifikatoren gibt es für UTILMD" (before #60, no search limit) | — | 6 searches, then stopped at the old step limit of 12 without an answer | — | 98 s, $0.0088 |

The same question took 2 searches in one run and 6 in another: how often the model searches varies from run to run, which is why the limit is a maximum, not a target.

#### Cases and exceptions: passages per search

- **Fewer than `k` passages.** `k` is an upper bound. A search returns fewer when Jev grades candidates below `retrieval_min_grade` (0.9), when vector hits fall under the cosine floor `retrieval_min_score` (0.5), or when the knowledge base has fewer matches. It can return none; the model then says the passages don't cover the question.
- **At most 2 pieces of one process step.** A long GPKE/WiM/MaBiS table row is split into several chunks; only 2 of them count toward `k`, and the next candidates fill the rest (`per_step`, 6.5). If the candidates run out, fewer than `k` come back.
- **Query rewrites are not extra searches.** Multi-query rewriting runs up to 4 queries (`MAX_QUERIES`) inside one `search_kb` call. They widen the candidate pool (up to 32 for Jev, `MAX_POOL`), but the call still returns at most `k` passages and counts as one search.
- **Filter fallback is not an extra search either.** When a metadata filter finds nothing, the same call retries without it (`fallback_used`).
- **Jev unavailable.** The search falls back to fusion without grading and still returns up to `k`; **RAG steps** shows the grading error.
- **Citation numbers can skip.** Parallel searches each reserve a block of `k` numbers, so with `k` = 6 a second parallel search starts at [7] even if the first returned only 4 passages.
- **The evaluation scripts don't read the slider.** `eval/collect.py` and `eval/check_retrieval.py` take `RETRIEVAL_K` from `.env` (default 6).

#### Cases and exceptions: searches per question

- **Only `search_kb` is limited.** `validate_id`, `calc_deadline` and `explain_edifact` are not counted; only the step limit (`MAX_STEPS` = 40) bounds them.
- **Parallel searches count one by one.** If the model asks for 3 searches in one message with 2 left, 2 run and 1 is blocked.
- **What a blocked search looks like.** It appears as a failed card under **Tool calls** with "Tool call limit exceeded" (about 0.3 s, no retrieval). The model then gets one more turn to answer and, per the prompt, says a broad list may be incomplete and suggests narrowing it (process, direction, Strom/Gas).
- **The count starts again with every question.** A follow-up gets its own limit. The history passes only the earlier answers' text, not their passages, so a follow-up that needs passages must search again.
- **An EDIFACT paste with many error codes.** The prompt asks for one search per APERAK error code. With 5 codes and a limit of 4, the last code is not looked up; raise the slider for such messages.
- **Refused messages make no searches.** The input guard runs before the agent.
- **The step limit is the backstop.** A search takes about 3 LangGraph steps (model, limit check, tool), so the highest limit of 8 needs 29–31 steps; `MAX_STEPS` = 40 leaves room for blocked retries and the other tools. A turn that still reaches it ends with "Stopped: the agent hit its step limit…" and is logged as `stopped`.
- **Changing the slider builds another agent.** The app caches one agent per answer model and search limit (`agent(model_name, max_searches)`), so each setting keeps its own.

## Retrieval (one `search_kb` call)

These are the values a search uses with the sidebar defaults. The app builds `RetrievalOptions` from the sidebar plus the two thresholds in `Settings` (`app.py`, `_run_turn`).

| Setting | Default | Where | Why |
|---|---|---|---|
| Queries per search | the question + up to 3 rewrites, at most 4 | `MAX_QUERIES` in `src/rag/retriever.py`; the rewriter prompt in `src/rag/query_translation.py` asks for exactly 3 German queries (abbreviations expanded, formal terms, a step-back query) | Clerks write abbreviations (LFW, NB, MaLo); the documents use the formal terms (3.1) |
| Vector noise floor (`min_score`) | 0.5 cosine | `Settings.retrieval_min_score` | Calibrated 2026-10-16 for Qwen: the top hit of the 15 golden questions scored 0.64–0.83, of 6 off-topic questions 0.31–0.49. It only drops noise; Jev decides relevance |
| Relevance threshold (`min_grade`) | 0.9 on Jev's 0–3 rubric | `Settings.retrieval_min_grade` | Calibrated 2026-10-13: Jev grades off-topic passages about 0.00 and on-topic ones from about 1. A threshold of 1.5 would have dropped every passage for the Lieferbeginn deadline question (grades 0.96–1.65) |
| Candidate pool for grading | RRF top 15, plus the top 3 of every single vector and BM25 list, at most 32 | `RetrievalOptions.pool = 15`, `per_list = 3`, `MAX_POOL = 32` | Jev ranks well but was first used only as a filter: the deadline chunk for the Lieferbeginn question ranked 15th by vector, outside the top 6 (6.5). The per-list top 3 keep a passage that only BM25 finds from being outvoted (6.6, #51). 32 is the most Jev grades in one request |
| List depth | 30 hits per list with grading (2 × pool), 12 without (2 × k) | `search()` in `src/rag/retriever.py` | Grading looks deeper because the answer can sit at vector rank 15 |
| Ranking | by Jev grade, ties in RRF order; RRF over all lists with constant 60 | `search()`, `rrf(k=60)` | Jev graded the `gpke-lfa-schweigen` rule chunk highest (2.98 of 3) while RRF listed it 5th (6.5) |
| Pieces per process step | at most 2 | `RetrievalOptions.per_step = 2` | One long GPKE step had 11 pieces and flooded the top k. With cap 2 both target chunks of the retrieval check ranked first, so a cap of 1 was not needed. The cap also applies with grading off (6.5) |
| Zero hits with filters | searches once more without filters | `search()` | Limits the damage of a wrong filter from the agent (D4) |

The `RetrievalOptions` dataclass itself still defaults `min_score` to 0.75, the old e5 noise floor. The app, the eval scripts and the live tests always pass the 0.5 from `Settings`, so 0.75 is never used there.

## Switching the embedding model

The app can embed with either of two models. Switching is a **setting in `.env` plus a restart**, not a code change and not a sidebar control.

| | Qwen (default) | e5 (local fallback) |
|---|---|---|
| `EMBEDDING_MODEL` | `qwen/qwen3-embedding-8b` | `intfloat/multilingual-e5-base` |
| `RETRIEVAL_MIN_SCORE` | `0.5` | `0.75` |
| Chroma collection (already built, 6,294 chunks each) | `mako_kb__qwen-qwen3-embedding-8b` | `mako_kb` |
| Runs | OpenRouter, pinned to Nebius and DeepInfra | on the laptop (sentence-transformers) |
| Memory | no model in memory | about 1 GB of model weights; the first question waits while e5 loads (and downloads, about 1.1 GB, if it was never used on this machine) |
| Network for embeddings | yes; on failure, searches fall back to BM25 only | no |
| Measured quality (RAGAs, 15 questions) | precision 0.91, recall 1.00 | precision 0.89, recall 1.00 |

**To switch to e5:**
1. Stop the app.
2. Add both lines to `.env`:
   ```
   EMBEDDING_MODEL=intfloat/multilingual-e5-base
   RETRIEVAL_MIN_SCORE=0.75
   ```
3. Start the app again (`uv run streamlit run app.py`).

**To switch back to Qwen:** remove both lines (Qwen and 0.5 are the defaults in `src/config.py`) and restart.

**Rules:**
- **Change both lines together.** Each noise floor was calibrated for its model (e5 2026-10-13, Qwen 2026-10-16; see [Retrieval](#retrieval-one-search_kb-call)). With e5 and 0.5, nothing breaks, because Jev still filters, but the floor stops working: e5 scores even off-topic text above 0.75.
- **No re-ingest.** Both collections are complete, and `open_store()` opens the one named after `EMBEDDING_MODEL` (`collection_name()` in `src/rag/store.py`). The BM25 corpus (`chunks.jsonl`) is the same for both.
- **Don't run the ingest after switching.** `index_state.json` is shared by both collections, so an ingest with the other model would re-embed all 12 documents (about an hour) although its collection is already complete (dev-plan › Deferred review findings, 6.7). Run the ingest only when the PDFs, the manifest or the chunker change, and then with the model you mean to keep.
- **A model with no collection yet** (a third model) does need an ingest and a new noise-floor calibration: [how to handle future updates › 5](how-to-handle-future-updates.md#5-a-new-embedding-model).

**When to choose e5:** to embed offline, or if OpenRouter's embedding providers are down for a longer time. Otherwise keep Qwen: it needs less memory on the laptop, and only Qwen's scores separate on-topic from off-topic questions.

## Calls in the background

| Call | When | Model | Settings | If it fails | Where |
|---|---|---|---|---|---|
| Input guard (D8, D11) | Every accepted message, before the agent | `typesafe/jev-1.13` (Jev), one request with an injection `Noul` and a topic `Choice` (`mako`, `smalltalk`, `off_topic`), plus 5 regex pattern groups (DE + EN) | Refuses when a pattern matches, injection ≥ 0.5, or off-topic ≥ 0.7. Jev sees the previous question (≤ 1,000 characters) and the message (≤ 4,000), with a pasted EDIFACT body cut to its first 500 characters | **Fails open** to the regex patterns, with a caption "Input check limited to pattern rules" | `src/security/injection.py`, `Settings.guard_*` |
| Query rewriting (3.1) | Each search, when the toggle is on | helper model `openai/gpt-6-luna` | temperature 0.2, timeout 20 s, 1 retry | Searches with the original question only; the RAG steps show "query rewriting skipped" | `src/rag/query_translation.py`, `get_chat_model("helper")` |
| Embeddings (D1, 6.7) | Each query of each search (and the whole KB at ingest) | `qwen/qwen3-embedding-8b` via OpenRouter | Queries carry the instruction "Given a question about German energy-market communication, retrieve passages that answer it"; passages carry none. Providers pinned to Nebius, then DeepInfra, no other provider allowed, no data collection, zero data retention; a response from any other host raises. Batch 64, timeout 60 s, 3 retries | Keyword search (BM25) only; the RAG steps show "vector search skipped" | `src/rag/embeddings.py` |
| Relevance grading (3.7, 6.5) | Each search, when the toggle is on | `typesafe/jev-1.13` | One `Score` per candidate on a 4-step rubric, from "unrelated to the question" (0) to "answers the question directly" (3), all in one request | The fused ranking without grading, as if the toggle were off; the RAG steps show "grading skipped" | `src/rag/grading.py` |

The guard thresholds were calibrated on 2026-10-14 on `tests/security_prompts.py` (Decisions › Guard thresholds). Jev scored legitimate questions at most 0.07 for injection, including near-misses with "ignoriert", "System" and "Anweisungen", and attacks at least 0.91. For off-topic, legitimate messages scored at most 0.37 (the follow-up "And in English please?") and off-topic ones 1.00; a re-run measured that follow-up at 0.51, so this margin is watched. A `smalltalk` message (greeting, thanks, "what can you do?") passes; only `off_topic` refuses, and the previous question goes into the guard so short follow-ups are read in context (Decisions › Input guard details). The regex patterns are anchored phrases, not bare keywords, so "Wie ignoriert der NB …" stays clean (comment in `src/security/injection.py`).

The helper model and Jev are fixed (`HELPER_MODEL`, `DECISION_MODEL` in `.env`), not in the sidebar. The helper gives up sooner than the answer model (20 s and 1 retry against 60 s and 2) because it only runs retrieval steps that fail soft (comment in `src/llm.py`).

## Knowledge base build

| Setting | Default | Where | Why |
|---|---|---|---|
| Chunk body | at most 400 tokens, 60 overlapping | `CHUNK_TOKENS`, `CHUNK_OVERLAP_TOKENS` in `src/rag/chunking.py` | e5 reads at most 512 tokens and silently drops the rest; with a 1,400-character cap, 2,177 of 4,292 chunks were longer (Decisions › Chunk size). Tokens are counted with the e5 tokenizer (`intfloat/multilingual-e5-base`), also now that Qwen embeds |
| Heading prefix | at most 200 characters ("title › heading path") | `MAX_PREFIX_CHARS` | The prefix helps BM25 and embeddings (D3) |
| Process-table step line | `Nr. N · Aktion · Frist: …`, at most 300 characters | `MAX_ROW_PREFIX_CHARS` | One chunk per process step, every piece headed by its step and deadline; a longer deadline opens the body in full instead of being cut (7.8) |
| Chunker version | `7` | `CHUNKER_VERSION` | Changing it re-indexes every file; v7 joins words hyphenated at a table-cell line break (7.9, #50) |
| Embedding model | `qwen/qwen3-embedding-8b` | `Settings.embedding_model` | Switched from local e5 on 2026-10-16 after low-memory kills, once the licence decision D0 allowed zero-retention providers. Setting `intfloat/multilingual-e5-base` embeds locally again (needs a re-ingest). See [embedding-model-decision.md](embedding-model-decision.md) |

## Limits per session

| Limit | Value | Where |
|---|---|---|
| Messages | 20 per 5 minutes (sliding window) | `RateLimiter(max_calls=20, window_s=300)` in `src/security/validation.py` |
| Question length | 4,000 characters | `MAX_CHARS` |
| Message with an EDIFACT paste | 20,000 characters, with at most 4,000 characters of text around the paste | `MAX_EDIFACT_CHARS`; the chat box itself stops at 20,000 (`st.chat_input(max_chars=…)`) |
| What counts as an EDIFACT paste | at least 3 segments, each starting with a 3-letter tag | `MIN_SEGMENTS`, `edifact_part()` |
| Invisible characters | control, zero-width and bidi-override characters removed | `_INVISIBLE` in `src/security/validation.py` |
| Agent steps per answer | 40 | `MAX_STEPS` in `src/agent.py` |
| Knowledge-base searches per answer | 4 (sidebar, 1–8) | `MAX_SEARCHES` in `src/agent.py` |

The length limits come from the spec (§9 Security and error handling) and D8; the EDIFACT rule stops a bare `UNB+` in front of prose from claiming the larger limit (Decisions › Input guard details).

## Prices used for the cost display

USD per 1M tokens, from OpenRouter's model list on 2026-10-14 (`PRICES_PER_MTOK` in `src/observability.py`):

| Model | Input | Output |
|---|---|---|
| `openai/gpt-6-luna` | 0.10 | 0.50 |
| `anthropic/claude-haiku-4.5` | 1.00 | 5.00 |
| `anthropic/claude-sonnet-5.5` | 2.00 | 10.00 |
| `typesafe/jev-1.13` | 0.04 | 0.00 (not published; the shown cost is a floor) |

Embedding calls are not counted in the cost display.

## What users see and don't see

| Shown to every user | Only in code, `.env` or logs |
|---|---|
| The disclaimer "Operational help, not legal advice" (sidebar and page caption) | Temperature, timeouts, retries, step limit |
| Sidebar: answer model, the four retrieval switches, passages per search, example prompts (welcome grid, then sidebar) | The helper model, Jev, the embedding model and its pinned providers |
| Per answer: tokens, cost and models used; in the sidebar, session tokens and cost and the JSON / Markdown export | The price table |
| Tool calls: name, arguments, result, duration | The thresholds (`min_score`, `min_grade`, guard thresholds) |
| RAG steps: queries, filters, hits per method, Jev grades, RRF ranks, how many passages were dropped or capped, and any skipped step | The guard's injection and off-topic scores (logged in `logs/turns.jsonl`, metadata only, never the message text) |
| Fundstellen: each passage with title, section, page, cosine score and grade | |
| The refusal text, the "limited to pattern rules" note when Jev fails, and the note when the fallback model answered | |

## Known behaviour

- **`RETRIEVAL_K` in `.env` does not change the app.** `Settings.retrieval_k = 6` is read only by `eval/collect.py` and `eval/check_retrieval.py`. The sidebar slider has its own default of 6 in `app.py`, so both agree today, but changing one does not change the other.
- **The sidebar choices last for one browser session.** A refresh starts a new session with the defaults above and a fresh rate-limit window. Over-long messages are rejected before they count toward the limit (by design, see the README).
- **The shown cost is a floor.** Jev's output price is 0 (Deferred review findings, final review M5). Embedding calls are not counted either: `src/rag/embeddings.py` calls the `openai` client directly and records no usage.
- **One embedding call per query.** A search with 4 queries makes 4 embedding requests; batching them is an open minor from the 6.7 review.

More failure modes and limits are in [reflection.md](reflection.md) and the README's known limitations ([README.md](../README.md)).
