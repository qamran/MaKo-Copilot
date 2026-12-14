# Testing results

**Last updated:** 2026-10-19 · **Result:** 391 tests passed, 0 failed (97 s with coverage on) · **Line coverage:** 97% · **Branch coverage (combined):** 96%

This document covers how the MaKo Copilot is tested, what the automated tests cover, the manual and live checks, and what is not tested yet. The RAGAs runs and their numbers are in [evaluation.md](evaluation.md). Which test proves which requirement is in [requirements-map.md](requirements-map.md). The live demo and its timings are in [demo-walkthrough.md](demo-walkthrough.md).

Every number on this page was either measured on 2026-10-19 (marked *measured*) or taken from a committed file, which is named.

---

## 1. How to run

```bash
uv run pytest                                   # offline suite (default; live tests are deselected)
uv run pytest tests/test_retriever.py -v        # one file, test names shown
uv run pytest -m live                           # live suite: real OpenRouter calls, needs the built knowledge base
uv run --with pytest-cov pytest -q --cov=src --cov=app --cov-branch --cov-report=term   # with coverage
```

- **Offline tests make no model calls and cost nothing.** `pyproject.toml` sets `addopts = "-m 'not live'"`, so a plain `uv run pytest` never runs the live suite.
- **The live suite costs money**: about $0.05 per run (README › Tests). It also needs `data/vectorstore/`, built with `uv run python -m src.rag.ingest`.
- **Coverage tooling:** `pytest-cov` is not a project dependency. `uv run --with pytest-cov` adds it for one run only.
- **Memory:** run one heavy job at a time on a small laptop. The live suite loads the Chroma store, and long background jobs have been killed for lack of memory (dev-plan › Risks › Low memory).

---

## 2. Strategy

The app has two kinds of behaviour, and each is tested in its own way:

| Behaviour | Examples | How it is tested |
|---|---|---|
| **Deterministic code**: the same input always gives the same output | Input validation, injection heuristics, chunking, BM25, RRF fusion, reranking and the per-step cap, citation numbering, ID check digits, the deadline calendar, the EDIFACT checks, error mapping, cost, export, UI flow | **Automated offline tests** with pytest and fake models (sections 3–4) |
| **Model behaviour**: varies between runs and costs money | Does the agent pick the right tool? Does it cite the right source? Does Jev refuse attacks and let normal questions through? How good are the answers? | **Live suite** (`pytest -m live`), **RAGAs runs**, and a **browser smoke run** (section 5) |

### Layers

1. **Unit tests** (`tests/test_<module>.py`, roughly one file per `src/` module). Small, fast tests of single functions. The retriever and search-tool tests run on a small fixture knowledge base (a real Chroma store in `tmp_path`, with fake embeddings).
2. **Agent tests** (`tests/test_agent.py`). The real `create_agent` loop runs with a scripted chat model. The tests cover tool events, history, the iteration cap, tool durations, usage, and the answer-model fallback.
3. **UI tests** (`tests/test_app.py`). The whole page runs headless with Streamlit's `AppTest` (`AppTest.from_file("../app.py")`). The agent, store and guard are replaced with fakes. The tests type questions, click example buttons and sidebar toggles, and then check what is drawn: RAG steps, Fundstellen, tool cards, refusals, warnings, error messages, token and cost metrics, and the export buttons.
4. **Repo-consistency tests.** These check that the repo doesn't drift away from what it claims:
   - `test_docs.py`: README commands, relative links, demo files and test names exist, and README settings match the config defaults.
   - `test_repo_hygiene.py`: licensed downloads never reach git.
   - `test_fixtures.py`: the copied `hupe1980/mako` fixtures still have their licence.
   - `test_golden.py`: the RAGAs question set is well formed.
   - `test_eval_setup.py`: ragas stays out of the app's lockfile.
5. **Live suite** (`tests/live/`, marker `live`, deselected by default). Real OpenRouter calls against the real knowledge base, run on purpose after a change to retrieval, prompts or models (section 5).
6. **Evaluation and browser checks** (manual, paid). RAGAs runs ([evaluation.md](evaluation.md)) and a Playwright smoke run through the demo script ([demo-walkthrough.md](demo-walkthrough.md) › Timing).

### Rules that keep the tests safe and repeatable (`tests/conftest.py`)

| Fixture | Applies to | What it does | Why |
|---|---|---|---|
| `no_model_network` | every offline test (autouse) | Patches the sync and async transports of **both** `httpx` and `httpx2` (the separate HTTP stack that `langchain_typesafe`, the Jev client, uses). A request to `openrouter.ai`, `api.openai.com` or `api.anthropic.com` (or a subdomain of one) raises, is recorded, and **fails the test at teardown**. Tests marked `live` skip it. | A forgotten mock must fail rather than send a real, billed request. The test still fails even when a client library swallows the exception (the openai client wraps it in a connection error and retries). Added after the Sprint 1 review (#57). `test_network_guard.py` tests the guard itself (3 tests). |
| `api_key_env` | opt-in | Sets `OPENROUTER_API_KEY=test-key` and clears the `get_settings` cache before and after | `Settings()` validates without the real `.env`, and no real key is ever used in an offline test |
| `make_store` | opt-in | A Chroma store in `tmp_path` with `KeywordEmbeddings` | A real vector store, isolated per test, with no model download |
| `make_corpus` | opt-in | A Chroma store and a `BM25Index` over the same small set of chunks | Lets hybrid search, filters and fusion run on known data |

### Fakes (`tests/fakes.py`)

Models are replaced with fakes, so a test can check exactly what the app sends (prompts, delimiters, schemas, filter arguments) and what it does with the reply. No test depends on what a real model might say.

| Fake | Stands in for | How it behaves |
|---|---|---|
| `KeywordEmbeddings` | the embedding model (Qwen via OpenRouter, or local e5) | Deterministic, L2-normalised bag-of-words vectors over 15 MaKo terms (`malo`, `lieferbeginn`, `aperak`, …). Texts that share terms are similar, and texts without shared terms are nearly orthogonal. |
| `ScriptedChatModel` | the answer model in the agent | Returns pre-written `AIMessage`s in order, tool calls included, and records every message list it was sent |
| `FakeStructuredModel` | the helper model's `with_structured_output` (query rewriting) | Returns a fixed result and records the schema, the method and the messages |
| `FakeClassifier` | Jev (`TypeSafeClassifier`) for relevance grading | Answers `Score` questions with fixed values and reports usage |
| `FakeGuardClassifier` | Jev for the input guard | A fixed injection probability and topic distribution, or a raised error (for the fail-open path) |

---

## 3. Test inventory

Counts were *measured* with `uv run pytest --collect-only -q`: 444 tests collected, 391 offline and 53 live.

### Offline suite

| File | Tests | What it covers |
|---|---:|---|
| `test_app.py` | 40 | Whole-page UI with `AppTest`: an answer shows RAG steps and Fundstellen; sidebar toggles reach the search; citation numbers across two or parallel searches; BM25-only hits labelled; tool cards (name, input, result, duration; failed call shows its error); grading and embedding failures shown in the RAG steps; candidates and RRF order; empty knowledge base and missing key give friendly errors; too-long question warns; the rate limit stops the 21st message; injection and off-topic refused before the agent and kept out of the history; the guard gets the previous question; disclaimer; tokens per answer and session totals; logging (outcomes without the question text, refusals with the guard decision, a logging error never breaks the answer); example buttons (run a turn, respect the rate limit, used once); pastes delimited, also in the history; failures before and after streaming are friendly and kept out of the history; JSON and Markdown export; model switch keeps the history; unavailable model message; a withdrawn answer model falls back, and the fallback note stays out of the agent's history |
| `test_injection.py` | 44 | Heuristic patterns (direct attacks flagged, normal questions not, flags name the pattern); the guard: one Jev request per question, heuristics override a clean Jev verdict, the injection threshold, off-topic refused but smalltalk allowed, previous question in the state, EDIFACT pastes shortened for Jev but still checked, a bare `UNB+` hides nothing, injection inside EDIFACT segments, delimiter spoofing with attributes, prose around a paste checked, Jev failure and malformed Jev answers fall back to the heuristics, usage recorded, refusal texts for each reason |
| `test_retriever.py` | 35 | Cosine scores and the noise floor; sorting, `k` and the threshold; blank query; metadata passed through; RRF rewards documents found by several lists; filters build a Chroma `where` and restrict both sides; filters can be switched off; zero hits with filters → unfiltered retry; hybrid finds an exact code the vector side misses; rewrites add queries, a failing rewrite is recorded; Jev grades drop and reorder passages, ties keep the RRF order, a wider pool lets a low-RRF candidate win, grader errors fall back to the RRF top k; pool size limits; the per-step cap (two pieces per step, other sections are other steps, prose never capped); each list's top hits are graded (#51); embedding failure falls back to BM25 and is recorded; friendly provider errors in the RAG steps |
| `test_errors.py` | 25 | Provider and Python errors mapped to friendly text; unavailable or invalid models name the setting and the sidebar switch; other bad requests stay generic; only model-availability errors count as "unavailable" (content problems don't) |
| `test_chunking.py` | 18 | Heading hierarchy and page per offset; heading markup cleaned; empty sections dropped; prefix and metadata; the token cap (body ≤ 400 e5 tokens, tables within e5's input limit); long heading prefixes shortened; table of contents not in the path; process tables (#48): rows reassembled into one chunk per step, page of the first line, prose kept, empty header cells tolerated, the row prefix repeated in every piece, other tables unchanged, a long deadline cell kept in full; chunker version bumps re-index |
| `test_deadlines.py` | 18 | Verified cases from the deadline research; the WiM corridor (both ends); windows before an anchor; skipped non-working days explained and the source cited; every rule has a source; the tool returns a record and refuses unverified years; ÜT on a non-working day; ÜT and holiday assumptions stated in the output |
| `test_edifact.py` | 17 | Tokenizer (release characters, line breaks, UNA delimiters, UNA with a space as release); the copied fixtures parse cleanly; APERAK details extracted; wrong UNT count; mismatched references; DTM checks; an invalid MaLo inside a message; missing final terminator; segment labels; non-EDIFACT input reported; output points the agent to `search_kb`; several messages in one interchange; line break inside a segment; a paste cannot open a `<quelle>` block; the tool reads the paste from the user's message |
| `test_agent.py` | 16 | Tool events then text; history reaches the model; a runaway agent stops with a message; prompt rules (incl. the answer-discipline rules from the RAGAs run); helper output inside a tool never reaches the answer; tools and prompt; tool results carry call id and duration; failed tool calls carry their error; turn usage collects answer, helper and Jev; tool duration excludes argument streaming; fallback (#55): an unavailable model falls back, but not after a tool ran and not for a rate limit, and a failing fallback surfaces its error |
| `test_eval_report.py` | 15 | RAGAs report: aggregation by language; public rows without text; Markdown without passages or answers; the leak check (short copied runs, escaped JSON); the disclaimer removed before judging; tool-using answers flagged; duplicate passages counted once; expected judge calls; the cold-run cost stated |
| `test_observability.py` | 13 | Usage per model and its price; dated model names; an unknown model makes the cost unknown; session merge; usage callback; classifier usage; one JSON log line per turn, unknown fields rejected, never the API key; log directory; thread safety under parallel tools; every selectable answer model and every fallback model has a price |
| `test_ids.py` | 11 | Official examples; MaLo type and issuer; wrong check digit names the expected one; normalising; MP-ID vs GLN; 11-character IDs by type letter; MeLo length and charset only; unknown and empty input; the tool returns text and a record; Unicode digits rejected; MaLo starting with 0 |
| `test_pdf.py` | 11 | Pages numbered from 1; headers and footers stripped (changing page numbers); repeated table rows and headings kept; short documents left alone; HTML markup removed (#46); comparison signs survive; split words joined at a cell line break (#50), real hyphens and coordinated compounds kept; chunker version bumps |
| `test_validation.py` | 11 | Empty input; stripping; control and invisible characters removed, line breaks kept; the 4,000-character limit; EDIFACT pastes get the larger limit; `UNB+` on prose is not EDIFACT; EDIFACT needs real segments; rate limiter (20 per window, then the wait); pastes delimited |
| `test_config.py` | 10 | Defaults; env override; missing or blank key; key masked in `repr`; `.env` anchored at the project root; `.env.example` safe to uncomment; answer-model choices; the fallback order never names the model itself |
| `test_ingest.py` | 10 | First run indexes everything; a re-run adds nothing; a changed file replaces its chunks; a file removed from the manifest loses its chunks; a missing PDF names the fix; manifest, chunker-version and embedding-model changes re-index; old state migrated without a re-index |
| `test_sources.py` | 10 | Manifest loading and validation (unknown doc type, duplicates); download skips existing files and rejects HTML error pages and HTTP errors; network errors; `SOURCES.md` lists every document; the CLI without `.env` prints a hint, not a traceback |
| `test_llm.py` | 8 | Answer and helper models point at OpenRouter; unknown role rejected; Jev via OpenRouter; the helper fails fast; no beta warning; only the answer model can be overridden per call |
| `test_eval_collect.py` | 7 | RAGAs collection: passages in citation order, tools recorded, turns without a search marked, an uncited "not covered" answer is a refusal, a fresh turn per item, the real golden file loads, contexts deduplicated, each search's queries recorded |
| `test_answer.py` | 7 | Passages numbered in `<quelle>` tags; a passage cannot close its delimiter; attributes sanitised; "no passages" is explicit; text from strings and content blocks; numbering offset |
| `test_search_tool.py` | 7 | The model sees only the search arguments; agent-filled filters reach the search; citation numbering across sequential and parallel searches, reset per question |
| `test_embeddings.py` | 6 | e5 query/passage prefixes; Qwen: batched, unprefixed documents pinned to zero-retention providers, the instruction on queries, a reply from another provider fails closed, empty input makes no call, the allowed providers match the routing pin |
| `test_export.py` | 6 | Records carry sources, tools, usage and status; passage texts never leave the app; JSON round trip; Markdown reads like the chat; failed turns are errors, not refusals; no tool text for a card without an artifact |
| `test_mako_calendar.py` | 6 | Easter and Buß- und Bettag; holiday union incl. regional and MaKo days; matches the `holidays` package for the next five years; working-day rules and arithmetic; non-working days listed with reasons |
| `test_docs.py` | 6 | README setup commands in order; commands point at real modules; relative links in the README, demo walkthrough, reflection and requirements map resolve; demo files and named tests exist; only one secret named, no key; README model settings match the config defaults |
| `test_bm25.py` | 5 | Tokenizer keeps codes; an exact code ranks first; metadata filter; no overlap → nothing; load from JSONL, missing file tolerated |
| `test_grading.py` | 4 | One `Score` question per passage in one request; the 0–3 rubric; more than 32 passages refused; the pool limit matches Jev's limit |
| `test_golden.py` | 4 | Golden questions: fields and unique ids, both languages, references point at research notes, references are short paraphrases |
| `test_examples.py` | 3 | Every example prompt passes validation; the paste example is the demo APERAK; both languages and every tool covered |
| `test_fixtures.py` | 3 | `hupe1980/mako` fixtures present with their licence; every message is a complete interchange; demo messages cover the three demo cases |
| `test_eval_setup.py` | 3 | The RAGAs project pins ragas; the app lock stays free of ragas; samples, venv and judge cache are gitignored |
| `test_network_guard.py` | 3 | An unmocked OpenRouter call fails loudly; async clients are guarded; Jev's `httpx2` stack is guarded |
| `test_query_translation.py` | 3 | Up to three clean queries; JSON schema and prompt; the prompt asks for expansion, formal terms, a step-back query and kept codes |
| `test_judge_spread.py` | 2 | Judge spread: range, deviation and extremes; reads every result file |
| `test_store.py` | 2 | e5 keeps its collection and other embedding models get their own; the factory picks the backend by model id |
| `test_repo_hygiene.py` | 1 | Licensed downloads never reach git |
| `test_scaffold.py` | 1 | Packages import |
| **Total** | **391** | |

Some tests are parametrised (the same test runs with several inputs). That is why `test_injection.py` and `test_retriever.py` have more tests than test functions.

### Live suite (`tests/live/`, 53 tests)

| File | Tests | What it checks |
|---|---:|---|
| `test_guard_live.py` | 39 | Real Jev guard: a calibration table (prints every probability); every adversarial prompt refused; normal questions, follow-ups and real EDIFACT pastes pass; off-topic refused (lists in `tests/security_prompts.py`) |
| `test_tools_live.py` | 4 | An ID question uses `validate_id`; a deadline question uses `calc_deadline`; a pasted APERAK is explained with the AHB; an uncovered deadline is not guessed |
| `test_agent_live.py` | 3 | A German question gets a cited German answer; an English question gets an English answer; the agent fills a filter for a named message type |
| `test_openrouter.py` | 3 | The answer model streams; Jev flags an injection; the fallback answer model works with this key (#55) |
| `test_rag_models.py` | 2 | Rewrites keep codes and expand abbreviations; Jev grades the relevant passage highest |
| `test_e5.py` | 1 | Real e5 ranks a related passage higher |
| `test_openrouter_embeddings.py` | 1 | Qwen via OpenRouter ranks a related passage higher (synthetic sentences only) |

---

## 4. Measured coverage

*Measured* on 2026-10-19 (Python 3.12.14, Windows) with:

```bash
uv run --with pytest-cov pytest -q --cov=src --cov=app --cov-branch --cov-report=term
```

Result: **391 passed, 53 deselected in 96.95 s**, about 1 min 46 s wall time including the one-off pytest-cov install.

**Line coverage** is the share of code lines that at least one test runs. **Branch coverage** also checks that both sides of every `if` are taken. The report's "Cover" column combines the two. Three totals, from the same run:
- **lines:** 1,795 statements, 50 missed → **97.2%**;
- **branches only:** 506 branches, 472 taken, 34 missed (on 32 partly taken lines) → **93.3%**;
- **combined** (the report's `Cover`): **96%**.

A covered line has been *run*, not necessarily *checked*. Coverage shows what isn't tested, but a high number doesn't prove that the tests assert the right things (section 6 has an example).

| Module | Stmts | Missed | Branches | Partly taken | Cover | Not reached by tests |
|---|---:|---:|---:|---:|---:|---|
| `app.py` | 249 | 5 | 78 | 6 | 97% | EDIFACT segment table and plain-text output in a tool card (117–118, 122); "per-step cap" line in the RAG steps (145); the "Input check limited to pattern rules" caption when Jev fails (253); some branches of the early-failure and stream loops |
| `src/agent.py` | 71 | 0 | 20 | 2 | 98% | a tool handler that returns something other than a `ToolMessage`; the fallback loop running out of models |
| `src/config.py` | 41 | 4 | 2 | 0 | 91% | `settings_or_exit()` (the CLI hint when `.env` is missing) |
| `src/errors.py` | 45 | 0 | 28 | 0 | 100% | |
| `src/examples.py` | 9 | 0 | 2 | 0 | 100% | |
| `src/export.py` | 48 | 0 | 22 | 0 | 100% | |
| `src/llm.py` | 22 | 0 | 4 | 0 | 100% | |
| `src/observability.py` | 86 | 0 | 20 | 0 | 100% | |
| `src/rag/answer.py` | 26 | 0 | 14 | 0 | 100% | |
| `src/rag/bm25.py` | 31 | 0 | 4 | 0 | 100% | |
| `src/rag/chunking.py` | 160 | 1 | 60 | 1 | 99% | an action name over 300 characters, cut with "…" (138; none exists in the KB, dev-plan › Process-table chunking) |
| `src/rag/embeddings.py` | 40 | 2 | 10 | 1 | 94% | loading the real `SentenceTransformer` for e5 (9–11; tests inject an encoder) |
| `src/rag/grading.py` | 15 | 0 | 2 | 0 | 100% | |
| `src/rag/ingest.py` | 74 | 9 | 16 | 1 | 89% | the `main()` CLI entry point (100–115) |
| `src/rag/pdf.py` | 37 | 0 | 4 | 0 | 100% | |
| `src/rag/query_translation.py` | 11 | 0 | 0 | 0 | 100% | |
| `src/rag/retriever.py` | 169 | 0 | 38 | 0 | 100% | |
| `src/rag/search_tool.py` | 45 | 1 | 10 | 3 | 93% | `parallel_slot` without a preceding AI tool-call message (63); some loop branches |
| `src/rag/sources.py` | 65 | 9 | 14 | 1 | 87% | the `main()` download CLI (84–92) |
| `src/rag/store.py` | 26 | 6 | 6 | 1 | 72% | `open_store` from real settings, which picks the per-model collection and the default directory (28–34; tests pass their own embeddings and directory) |
| `src/security/injection.py` | 56 | 0 | 6 | 0 | 100% | |
| `src/security/validation.py` | 57 | 2 | 18 | 2 | 95% | **the two EDIFACT length rejections** (58, 60); see section 6 |
| `src/tools/common.py` | 8 | 0 | 0 | 0 | 100% | |
| `src/tools/deadlines.py` | 82 | 1 | 16 | 2 | 97% | the "unknown rule shape" error (108); a result without skipped days (133→135) |
| `src/tools/edifact.py` | 196 | 10 | 76 | 11 | 92% | a missing element (63–64); no UNH segment (129); UNZ message count wrong (146); unexpected DTM format code (158); a 303 date not in UTC (162); an empty ID in LOC/NAD (176); a message over the length limit (184); an unsupported message type (195); the Prüfidentifikator line in the output (227) |
| `src/tools/ids.py` | 70 | 0 | 22 | 1 | 99% | output for an ID without an issuer (one branch) |
| `src/tools/mako_calendar.py` | 56 | 0 | 14 | 0 | 100% | |
| `src/**/__init__.py` (4 files) | 0 | 0 | 0 | 0 | 100% | |
| **Total** | **1,795** | **50** | **506** | **32** | **96%** | lines 97.2%, branches 93.3% |

Not in scope of this measurement: `eval/` and `scripts/`. `test_eval_collect.py`, `test_eval_report.py` and `test_judge_spread.py` run code in `eval/`, but its coverage is not measured.

---

## 5. Manual and live checks

These use real OpenRouter calls or a real browser, so they are run on purpose, not on every change. None was re-run for this page; each row names the committed file that records it.

| Check | What it showed | Where recorded |
|---|---|---|
| **Live suite**, last recorded full run | **51 passed** (after the prompt rules 6.4, the HTML-tag fix 7.7 and row-level chunks 7.8). Two live tests were added later: the Qwen embedding test (`6be745c`, 2026-10-16) and the fallback-model test (`176a722`, 2026-10-19). No full-suite count has been recorded since then (see section 6). | dev-plan 6.4, 7.7, 7.8; [evaluation.md](evaluation.md) › Row-level chunks; README › Tests |
| Live suite after the switch to Qwen embeddings | The live tests took 6 min instead of 3.6 min | [evaluation.md](evaluation.md) › Qwen embeddings via OpenRouter |
| Fallback answer model (#55) | The course key can use `anthropic/claude-haiku-4.5`; verified by a live test | dev-plan › Decisions › Fallback answer model (7.10) |
| Final check on a fresh clone (7.4, 2026-10-14) | `uv sync` → ingest → app runs; 277 offline and 51 live tests passed (before the Phase 6 stretch features) | README › Tests; dev-plan 7.4 |
| Browser smoke run (Playwright, headless Edge, 2026-10-16) | Demo steps 1, 2 and 4–8 behaved as described; 4 expanders per answer; refusal box for steps 7 and 8; answers in 7–46 s; $0.0081 for the seven questions | [demo-walkthrough.md](demo-walkthrough.md) › Timing |
| RAGAs, 7 runs on 15 golden questions | Latest (Qwen embeddings): faithfulness 0.93, answer relevancy 0.86 (Qwen scale; 0.93 in an uncommitted e5 re-score), context precision 0.91, context recall 1.00. Baseline: 0.90 / 0.93 / 0.68 / 0.97 | [evaluation.md](evaluation.md) › Results |
| Does the RAGAs judge discriminate? (#56) | Spread per metric across the committed runs | [evaluation.md](evaluation.md) › Does the judge discriminate? |
| Guard threshold calibration | Injection: legitimate ≤ 0.07, attacks ≥ 0.91 → threshold 0.5. Off-topic: legitimate ≤ 0.37 (one re-run measured 0.51), off-topic 1.00 → threshold 0.7 | dev-plan › Decisions › Guard thresholds |
| Retrieval threshold calibration | Jev grade threshold 0.9; e5 cosine could not separate on-topic from off-topic; with Qwen, top-1 cosine 0.64–0.83 for golden questions and 0.31–0.49 for off-topic, so the floor is now 0.50 | dev-plan › Decisions › Retrieval thresholds; [evaluation.md](evaluation.md) › Qwen embeddings |
| Model switcher (6.3) | All three answer models answer with the right tool: $0.0005 / $0.0088 / $0.0226 per ID-check question | dev-plan › Decisions › Model switcher |
| Deadline rules | All 23 rules verified from page images of the determinations, cross-checked against `mako-fristen` | `docs/research/2026-10-13-1552-deadline-verification.md` |

---

## 6. What is not tested (gaps)

### A test that passes for the wrong reason

Two tests in `test_validation.py` don't reach the code they are named after:
- `test_edifact_paste_above_the_edifact_limit_is_rejected`;
- `test_prose_around_an_edifact_paste_must_fit_the_normal_limit`.

Coverage shows `validation.py` lines 58 and 60 (the two EDIFACT length rejections) are never run. The reason: both inputs have only one or two segments, and `edifact_part` needs at least `MIN_SEGMENTS = 3`. So both inputs are treated as plain text and stopped by the general 4,000-character limit. That message names both limits ("at most 4,000 characters (20,000 for an EDIFACT paste)"), so both assertions still pass.

**Risk:** medium. The limits work today, but a regression in the EDIFACT branch would go unnoticed. **Fix:** give both inputs at least three real segments (e.g. `UNB…'UNH…'UNT…'UNZ…'`) and assert the EDIFACT-specific wording.

### Small gaps in the automated tests (from section 4)

| Gap | Risk | How it could be tested |
|---|---|---|
| EDIFACT finding branches: no UNH, wrong UNZ message count, unexpected DTM format, 303 date not in UTC, over-long message, unsupported message type, Prüfidentifikator line | Medium: these are findings a clerk would act on | One small derived fixture per finding in `test_edifact.py`, like the existing broken variants |
| EDIFACT segment table in the tool card (`app.py` 117–118) | Medium: `explain_edifact`'s output is never drawn in an `AppTest` | An `AppTest` with a scripted `explain_edifact` call |
| `open_store` from real settings (per-model collection, default directory) | Low–medium: same as the 6.7 review minor | A test with `monkeypatch` settings and a fake `make_embeddings` |
| "Input check limited to pattern rules" caption | Low: the fail-open logic is tested in `test_injection.py`, only the caption is not | An `AppTest` with `FakeGuardClassifier(error=…)` |
| CLI entry points (`ingest.main`, `sources.main`, `settings_or_exit`) | Low: used at every setup and covered by the fresh-clone check | Tests with a temp `raw_dir` and a patched store |
| Real e5 model load | Low: covered by the live `test_e5.py` | — |

### Gaps recorded in dev-plan › Deferred review findings

- **No test for "no retry after streamed text"** (it uses the same flag as "after a tool", which is tested).
- **No test that the network guard catches an exception that the SDK swallows**, failing at teardown.
- The price test covers only the default models. An unpriced fallback set in `.env` would make the cost unknown.
- No test with a real `openai.APIConnectionError`, `open_store` picking the per-model collection, or `model_extra=None` (6.7 review).
- No test for the filter fallback combined with grading (6.5 review).
- Three chunker-version tests overlap (6.5 review).
- No export test with a pasted EDIFACT message (Phase 6 review).
- The live fallback test compares the model name literally (7.10 review).

### Bigger gaps

- **Model quality isn't checked by the offline tests.** They prove that the app sends the right prompt and handles the reply correctly, but not that the answers are right. That is what the live suite and RAGAs are for, and both are run by hand and cost money.
- **The live suite's current count is not recorded.** 53 live tests exist; the last recorded full run is 51 passed. Each of the two newer tests was verified on its own, but no full run with all 53 is recorded.
- **RAGAs is small.** 15 golden questions, one run per version, one judge. The scores show failure modes and orders of magnitude, not small differences ([evaluation.md](evaluation.md) › Limitations).
- **Security is pattern- and classifier-based.** The guard is tested against a fixed adversarial list (`tests/security_prompts.py`) offline and live. New attacks may still get through, and there is no regular red-team run.
- **No continuous integration.** There is no `.github/workflows/`; tests run locally only.
- **One Python version and one OS.** Measured on Python 3.12.14 on Windows only.
- **The browser check is a single recorded run**, not a repeatable test in the repo.
- **No load test.** The per-session rate limit is tested, but not many users at once.

---

## 7. Next steps

In order of value for effort:

1. Fix the two EDIFACT-limit tests so they reach `validation.py` lines 58 and 60.
2. Add derived EDIFACT fixtures for the untested findings, and an `AppTest` that draws an `explain_edifact` card.
3. Run the full live suite once (`uv run pytest -m live`, about $0.05) and record the count for all 53 tests.
4. Add a GitHub Actions workflow that runs the offline suite with coverage on every push. It is safe without secrets, because `no_model_network` blocks every model call.

See also: [technical-documentation.md](technical-documentation.md), [code-walkthrough.md](code-walkthrough.md), [core-concepts.md](core-concepts.md).
