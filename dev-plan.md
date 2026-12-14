# Development Plan

Specialised RAG + tool-calling chatbot built with **Streamlit**, **LangChain** and **OpenRouter**.
Requirements live in [task-description.md](task-description.md). Domain notes and option tables live in [docs/ideation/selected-domain.md](docs/ideation/selected-domain.md).

> **Status (2026-10-19):** All phases done: 0–5, 7 (incl. 7.8, row-level chunks for process tables), and the stretch items 6.1–6.4 (RAGAs evaluation, conversation export, answer-model switcher, prompt rules from the evaluation), each with an independent review. 6.5 (Jev reranking, #49), 7.9 (split words, #50), 6.6 (candidate pool, #51) 6.7 (Qwen embeddings via OpenRouter, #52–#54) and 7.10 (Sprint 1 review gaps, #55–#57) are done, each with a final review. Knowledge base rebuilt with chunker v7 and embedded with `qwen/qwen3-embedding-8b` via OpenRouter (6,294 chunks). Final check on a fresh clone of the `turing` repo passed (before 7.8). RAGAs on 15 golden questions with Qwen embeddings: faithfulness 0.93, answer relevancy 0.86 (Qwen scale), context precision 0.91, context recall 1.00 (on e5 after the candidate-pool fix 0.94 / 0.93 / 0.89 / 1.00; after the split-word fix 0.92 / 0.94 / 0.83 / 0.93; after row-level chunks 1.00 / 0.94 / 0.65 / 1.00; after the prompt rules 0.98 / 0.93 / 0.71 / 0.97; baseline 0.90 / 0.93 / 0.68 / 0.97). Plans in `docs/superpowers/plans/`. **Effort budget: ~5 working days.**

## Next steps

Done up to 2026-10-20: all phases, the stretch items 6.1–6.7, 7.10 (Sprint 1 review gaps, #55–#57), 7.11 (documentation set mirroring Sprint 1, #58), 7.12 (example prompts as a welcome grid, #59), 7.13 (search limit per question, #60), 7.14 (tooltips for the retrieval controls, #61), 7.15 (prompt inspector, #63), 7.16 (New conversation, #64) and 7.17 (helper tokens counted; the switches end to end, #65) and 7.18 (supported queries, #66). The requirements map quotes the brief for every entry and its Demo rows cover every part of each requirement (2026-10-20). A call-graph page was built and dropped unmerged (#62, not planned). The bonus challenges are assessed in `docs/bonus-challenges.md` (none taken on; the file is not committed yet). Smoke run 2026-10-16 passed (`docs/demo-walkthrough.md` › Timing).

1. **Schedule the project review** (course brief `125.md` › Submission). The project is complete; `docs/presentation-guide.md` is the preparation.
2. **Small follow-ups found while writing the docs** (none blocks the review; each needs an issue first):
   - `tests/test_validation.py`: `test_edifact_paste_above_the_edifact_limit_is_rejected` and `test_prose_around_an_edifact_paste_must_fit_the_normal_limit` pass without reaching the EDIFACT length checks (inputs have fewer than 3 segments); give them real segments (`docs/testing-results.md` › gaps).
   - `RETRIEVAL_K` only reaches the eval scripts, not the app's slider; `RetrievalOptions.min_score` still defaults to e5's 0.75 (the app passes 0.5) (`docs/default-settings.md`).
   - Run all 53 live tests once and record the result (the last recorded full run is 51/51; the Qwen and fallback live tests passed on their own).
   - ÜT in `CONTEXT.md` ("Übertragungstag") vs the agent prompt ("Übermittlungstag"): the sources only define it as "Tag des Empfangs der Übertragungsdatei"; the user decides which wording is right.
3. **Rebuild (user plan, 2026-10-26):** the user plans to rebuild the app from scratch with another tool, without Streamlit (Python backend + TypeScript UI). Requirements: `docs/superpowers/specs/2026-10-26-1909-rebuild-requirements.md`.
4. Optional: the review minors under Deferred review findings (e.g. one embedding call per search instead of one per query).

---

## How we work

Each phase follows the same loop and uses the skills from `CLAUDE.md`:

1. **Plan:** `superpowers:writing-plans` turns this phase into a bite-sized implementation plan in `docs/superpowers/plans/`, based on the approved spec.
2. **Build:** `superpowers:executing-plans` or `superpowers:subagent-driven-development`; every feature uses `superpowers:test-driven-development`. Use library skills as needed (`langchain-skills:*`, `developing-with-streamlit`).
3. **Verify:** `superpowers:verification-before-completion` before ticking a box; `superpowers:systematic-debugging` for failures.
4. **Review:** an independent review after each major milestone (each phase): a fresh reviewer subagent on the most capable model checks the phase's commits against the plan and spec. Critical and Important findings are fixed test-first before the next phase starts.

**Issue tracking:** every task below has a GitHub issue (`(#N)` after its title) in a milestone per phase, labelled `phase-N` plus a type label. The only remote is `origin` = [qamran/MaKo-Copilot](https://github.com/qamran/MaKo-Copilot) (branch `master`; renamed from `qamran/sprint2_project` on 2026-12-14).

The course submission repo [TuringCollegeSubmissions/qshahz-AE.AFA.updated0209.2.5](https://github.com/TuringCollegeSubmissions/qshahz-AE.AFA.updated0209.2.5) (`main`) was a full mirror up to `03d5870` (#66), with the same issue numbers. Its `turing` remote was removed on 2026-12-14 and it is no longer pushed to. Older plans and docs still mention `git push turing master:main` and `scripts/gh-both.sh`; ignore those.

Rules:
- Every commit references its task's issue, e.g. `feat(tools): MaLo check digit (#22)`.
- The commit that finishes a task ends its message with `Closes #N`; tick the box here in the same commit.
- Push after each finished task: `git push origin master`.
- Make every other issue change (create, comment, close by hand, label) with `gh` on `qamran/MaKo-Copilot` only, not with `scripts/gh-both.sh`.
- New work found along the way gets its own issue (and a task line here) before it is built.

The tasks below are deliberately **not** bite-sized yet. The step-by-step implementation tasks (with tests and file paths) come out of the approved spec via `writing-plans`, one phase at a time.

## Effort budget and order

**Budget:** about 5 working days of effort in total (the user's estimate, not a calendar). Phases run in order; per-phase hours below are estimates to keep the total in check.

| Phase | Effort |
|---|---|
| 0 Design and spec | ~0.5 day |
| 1 Setup | ~2 h |
| 2 KB and basic RAG | ~5 h |
| 3 Advanced RAG | ~5 h |
| 4 Tools and agent | ~6 h |
| 5 Security, errors, observability | ~4 h |
| 7 Polish and submission | ~4 h |
| 6 Stretch | only if budget remains |

**Critical path:** spec → setup → ingest → retriever → agent → UI. Tools (Phase 4) only depend on setup and can be pulled earlier if RAG is blocked (e.g. on documents).

---

## Phase 0: Design and spec

**Skills:** `superpowers:brainstorming` (architectural path), `mattpocock-skills:research`, `mattpocock-skills:grilling`, `mattpocock-skills:domain-modeling`.
**Done when:** the spec in `docs/superpowers/specs/` is approved and the plan for Phases 1–2 is written.

- [x] **0.1 Requirements and scoping** (#1) (answers in `selected-domain.md`)
  - [x] Domain options scored and E1 selected ([domain-options.md](docs/ideation/domain-options.md))
  - [x] Primary user, language, KB sources, MVP tools, deadline, agent architecture
- [x] **0.2 Design decisions** (#2) (one per message, recorded in Decisions)
  - [x] D1 Embeddings → local `multilingual-e5-base`
  - [x] D2 Chat model → `openai/gpt-6-luna` for helper and answer calls (two settings); Haiku 5.5 is blocked by the course key's guardrail
  - [x] D3 Chunking → `pymupdf4llm` + heading-based split + manifest metadata
  - [x] D4 `search_kb` → agent fills filter args; artifact carries the steps
  - [x] D5 EDIFACT explainer → structural checks + segment dictionary (extensions b, c in Later)
  - [x] D6 Deadline calculator → GPKE non-EEG + WiM MSB change; ID validator per research
  - [x] D7 UI layout → A, chat with inline expanders + sidebar
  - [x] D8 Security → heuristics + Jev classifier (D11); validation, delimiting, error mapping
  - [x] D9 Testing → offline unit tests + opt-in live suite of golden questions
  - [x] D10 EDIFACT samples → copy `hupe1980/mako` fixtures (MIT), derive variants, own demo messages
  - [x] D11 Jev decision model → input guard (injection + off-topic) and relevance grading of retrieved passages
- [x] **0.3 Research** (#3) ([findings](docs/research/2026-10-13-1254-mako-facts-and-licences.md))
  - [x] Verify licences, current format release, ID check digits, GPKE deadlines, APERAK codes
  - [x] D0 Licence handling for EDI@Energy docs → (a) local use for the course only (see Decisions)
  - [x] Re-read the partially verified deadline pages (WiM meter-operator change, 06:00 deregistration answer) before 4.2 → all verified from page images, mako-fristen agrees ([deadline verification](docs/research/2026-10-13-1552-deadline-verification.md))
  - [x] Fold verified facts into D6 and the KB source list (licence caveats for the README are task 7.1)
- [x] **0.4 Glossary:** (#4) `CONTEXT.md` with the core MaKo terms (MaLo, MeLo, APERAK, AHB, MIG, GPKE, …) (`mattpocock-skills:domain-modeling`, ~30 min)
- [x] **0.5 Spec** (#5)
  - [x] Write `docs/superpowers/specs/2026-10-13-1254-mako-copilot-design.md` and commit
  - [x] Self-review (placeholders, contradictions, scope)
  - [x] ~~Short stress-test with `mattpocock-skills:grilling`~~ skipped (optional; the milestone reviews covered it)
  - [x] User approves the spec (2026-10-13)
- [x] **0.6 Implementation plan** (#6) for Phases 1–2 with `superpowers:writing-plans`

## Phase 1: Project setup (~2 h)

**Done when:** `uv run streamlit run app.py` shows a working, streaming chat.

- [x] **1.1 Scaffold:** (#7) `uv init` (Python 3.12); add deps (`streamlit`, `langchain`, `langchain-openai`, `langchain-community`, `langchain-chroma`, `rank-bm25`, `pydantic-settings`, `pytest`, plus the embedding package from D1)
- [x] **1.2 Config:** (#8) `src/config.py` (pydantic-settings) reads `OPENROUTER_API_KEY`, `HELPER_MODEL`, `ANSWER_MODEL`, `DECISION_MODEL` (Jev) and the embedding model; `.env.example` mirrors the keys
- [x] **1.3 LLM factory:** (#9) `src/llm.py` with `ChatOpenAI(base_url="https://openrouter.ai/api/v1", …)` and a Jev `TypeSafeClassifier(base_url="https://openrouter.ai/api")` (D11), cached with `st.cache_resource`
- [x] **1.4 Smoke test:** (#10) minimal Streamlit chat that streams a reply
- [x] **1.5 Hygiene:** (#11) `.gitignore` for `.env`, `.venv/`, `data/vectorstore/`, `data/raw/`, `logs/`; `pytest` runs green

## Phase 2: Knowledge base and basic RAG (~5 h)

**Depends on:** 1.1–1.3, D1, D3, research (source list).
**Done when:** a KB question returns an answer with the correct sources shown in the UI.

- [x] **2.1 Collect documents** (#12) into `data/raw/`
  - [x] BNetzA determinations: GPKE, WiM, MaBiS (BK6-24-174, BK6-22-024); cite, don't alter (CC BY-ND claim)
  - [x] EDI@Energy (valid from 01.10.2026): UTILMD AHB 2.2/MIG S2.2, MSCONS AHB 3.2/MIG 2.5, APERAK AHB 1.1/MIG 2.2, Prüfidentifikatoren 4.0, per D0
  - [x] Downloads via the bdew-mako.de JSON index (`/api/documents`)
  - [x] MsbG (gesetze-im-internet.de)
  - [x] `data/raw/SOURCES.md`: URL, version, date, licence per file
- [x] **2.2 Ingest pipeline** (#13) `src/rag/ingest.py` (`python -m src.rag.ingest`)
  - [x] `data/raw/manifest.yaml` with document-level metadata per file
  - [x] PDF → Markdown with `pymupdf4llm`; clean headers/footers
  - [x] Heading-based split + size cap + heading prefix; metadata per chunk (D3)
  - [x] Embed into Chroma (`data/vectorstore/`); persist BM25 corpus
  - [x] Re-run is idempotent (rebuild or skip unchanged)
- [x] **2.3 Basic retrieval:** (#14) similarity search with `k` and score threshold; tests on a small fixture KB
- [x] **2.4 Answer chain + Sources panel:** (#15) domain system prompt (answer from context, cite, "I don't know"); retrieved text wrapped in delimiters; expandable Sources panel (text, source, page, score)

## Phase 3: Advanced RAG (~5 h)

**Depends on:** Phase 2. **Done when:** sidebar toggles visibly change retrieved chunks, and answers carry citations.

- [x] **3.1 Query translation:** (#16) multi-query rewriting (DE/EN, expand abbreviations); sidebar toggle
- [x] **3.2 Structured retrieval:** (#17) filter args on `search_kb` filled by the agent (D4) → Chroma `where` + BM25 pre-filter; zero-hit fallback; toggle
- [x] **3.3 Hybrid search** (#18) *(hard optional)*: BM25 + vector fused with RRF; toggle
- [x] **3.4 `search_kb` result object:** (#19) chunks + intermediate steps (queries, filters, per-method scores) per D4
- [x] **3.5 UI:** (#20) RAG-step view (queries → filters → hits); inline citations `[1]`, `[2]` mapped to the Sources panel
- [x] **3.6 Multi-language check:** (#21) same question in DE and EN gives an answer in the question's language
- [x] **3.7 Relevance grading (Jev):** (#41) score every retrieved passage against the question in one Jev request; drop passages below a calibrated band; show the scores in the RAG steps; sidebar toggle (D11)
- [x] **3.8 Re-index on manifest or chunker changes:** (#42) fingerprint = PDF + manifest entry + chunker version; migrate old state
- [x] **3.9 Agent** (moved from 4.4, approved 2026-10-13): (#25) `create_agent` with `search_kb` (Phase 4 adds the 3 domain tools); system prompt; iteration cap

## Phase 4: Domain tools (~5 h)

**Depends on:** Phase 1 (tools), Phase 3 (agent, 3.9). **Done when:** each tool can be triggered from chat and its card shows in the UI.

- [x] **4.1 `validate_id`:** (#22) MaLo (11 digits, BDEW check digit, **not Luhn**) and other 11-character IDs (NeLo, TR, SR, … with letters mapped to ASCII); MeLo only length (33) and charset, since its structure sits in a paid VDE standard; Pydantic schema; unit tests with valid/invalid IDs
- [x] **4.2 `calc_deadline`:** (#23) GPKE working day = not Sat/Sun, not a holiday in **any** Bundesland, 24.12 and 31.12 count as holidays; deadlines per BK6-24-174 / BK6-22-024; supported processes listed explicitly; unit tests on edge cases (weekends, holidays, year end)
- [x] **4.3 `explain_edifact`:** (#24) tokenizer (UNA/UNB/UNH… segments, escape chars), segment dictionary for UTILMD/MSCONS/APERAK, obvious-error checks; DTM format codes per the sample research (303 with +00; 203 flagged as legacy); fixtures from 4.6
- [x] **4.5 UI tool cards:** (#26) name, args, result, duration; `st.status` for long steps
- [x] **4.6 Test and demo data (D10):** (#27) copy 3–5 `hupe1980/mako` fixtures + `LICENSE-MIT` into `tests/fixtures/edifact/`; derive broken variants and APERAK Z-code cases; write 3–5 demo messages with fake IDs (broken MSCONS, APERAK rejection, UTILMD switch)

## Phase 5: Security, errors and observability (~4 h)

**Done when:** an adversarial prompt list in `tests/` is handled correctly, and token/cost per turn shows in the sidebar.

- [x] **5.1 Input validation:** (#28) empty guard, max length (4k / 20k for EDIFACT), control-char stripping, per-session rate limit
- [x] **5.2 Prompt-injection protection** (#29) *(medium optional)*: DE/EN heuristic patterns + Jev injection check (`Noul`, D11) per user message (EDIFACT pastes skip it); retrieved text treated as data
- [x] **5.3 Domain safety:** (#30) disclaimer (operational help, not legal advice); off-topic refusal driven by a Jev `Choice` in the same request as the injection check (D11)
- [x] **5.4 Error handling:** (#31) OpenRouter errors, rate limits, timeouts, empty vector store → friendly `st.error`
- [x] **5.5 Token and cost display** (#32) *(medium optional)*: `usage_metadata` per turn, price table, sidebar metrics
- [x] **5.6 Logging:** (#33) structured logs to `logs/`, no secrets
- [x] **5.7 Tool durations:** (#43) measure inside a `wrap_tool_call` middleware (Phase 4 review finding)

## Phase 6: Stretch (only if ahead of schedule)

- [x] **6.1 RAGAs evaluation:** (#34) ~20 Q/A pairs in `eval/` (hard optional)
- [x] **6.2 Conversation export:** (#35) JSON/MD via `st.download_button` (easy optional)
- [x] **6.3 Model switcher:** (#36) sidebar choice of answer model (medium optional)
- [x] **6.4 Answer-discipline prompt rules:** (#47) from the RAGAs findings: deadline wording as in the passage, never contradict or fill gaps, answer language; re-run: faithfulness 0.90 → 0.98; 51 live tests pass
- [x] **6.5 Ranking within process tables:** (#49) B: Jev grades the top 15 fused candidates and the best k are kept sorted by grade; C: at most 2 pieces per process step; RAGAs: precision 0.65 → 0.83 ✓, recall 1.00 → 0.93 ✗ (one English question whose passage never reaches the candidates; see `docs/evaluation.md`)
- [x] **6.6 Candidate pool keeps each list's top hits:** (#51) RRF top 15 + the top 3 of every vector/BM25 list go to Jev (≤ 32); eval samples record each search's queries; RAGAs: recall 0.93 → 1.00, precision 0.83 → 0.89, faithfulness 0.92 → 0.94; the device-takeover answer is correct again
- [x] **6.7 Embeddings via OpenRouter (Qwen):** (#52 fingerprint, #53 embeddings + BM25 fallback, #54 re-ingest + calibration + RAGAs) `qwen/qwen3-embedding-8b` pinned to the zero-retention providers Nebius/DeepInfra; e5 kept as the local fallback; D0 revised by the user 2026-10-16 (plan `docs/superpowers/plans/2026-10-16-0932-qwen-embeddings.md`); RAGAs vs e5: recall 1.00, precision 0.89 → 0.91, faithfulness 0.94 → 0.93; noise floor 0.50; answers slower (≈ 30 s vs 11 s per question); ingest 67 min, not faster

## Phase 7: Polish and submission (~4 h)

- [x] **7.1 README:** (#37) setup, architecture, screenshots, source/licence notes, known limitations
- [x] **7.2 Reflection:** (#38) failure modes, edge cases, improvements (graded)
- [x] **7.3 Demo script:** (#39) 5–6 questions covering RAG, each tool, a refusal, an injection attempt, a German and an English question
- [x] **7.4 Final check:** (#40) fresh clone → `uv sync` → ingest → app runs; `uv run pytest` green; final code review
- [x] **7.5 Example prompts:** (#44) sidebar buttons for RAG (DE/EN), each tool and a pasted APERAK; same input path as typed questions (spec §8 gap)
- [x] **7.6 Phase 5 review minors:** (#45) M1 test, M3 heuristics, M4 lock, M5 log catch (cuttable)
- [x] **7.7 HTML tags in PDF text:** (#46) `<br>`, `<mark>`, `<sup>`, `<u>` removed at extraction (chunker v4); re-ingest: 5,884 chunks, 0 tags; 51 live tests pass
- [x] **7.8 Row-level chunks for process tables:** (#48) GPKE/WiM/MaBiS `Nr. | Aktion | Frist` rows reassembled across continuation lines and page breaks, one chunk per row, every piece prefixed with step, action and deadline (chunker v6; v5 cut long deadline cells, caught by a live test); re-ingest: 6,303 chunks; 51 live tests pass; RAGAs: recall 1.00 on `gpke-lfa-schweigen` and on all 15, faithfulness 1.00, but precision 0.71 → 0.65 (ranking among sibling steps)
- [x] **7.9 Words split at a table-cell line break:** (#50) `Verpflichtungs-<br>anfrage` became "Verpflichtungs- anfrage" (≈ 2,600 in the KB); joined in `clean_markup` (compounds keep the hyphen, "Ein- und" stays); chunker v7, 6,294 chunks; found when the 6.5 RAGAs run lost recall on `wim-geraeteuebernahme-angebot`; BM25 now finds that passage (rank 3), but recall stayed 0.93
- [x] **7.10 Sprint 1 review gaps:** (#55 automatic fallback answer model `anthropic/claude-haiku-4.5` with its price, #56 "Does the judge discriminate?" with the measured spread (`eval/judge_spread.py`), #57 offline tests fail loudly on an unmocked model call, httpx and httpx2) from `docs/sprint1_review.md`; final review: 3 Important + 2 doc findings fixed (Jev's httpx2 stack guarded, the fallback note kept out of the agent's history, moderation/context-length errors never retried on another provider)
- [x] **7.11 Documentation set mirroring Sprint 1:** (#58) `docs/project-documentation.md`, `technical-documentation.md`, `code-walkthrough.md`, `core-concepts.md`, `default-settings.md`, `presentation-guide.md`, `testing-results.md`, and `requirements-map.md` rewritten in the Sprint 1 layout; README › Documentation indexes the set; `tests/test_docs.py` checks every document's links (2026-10-19)
- [x] **7.12 Example prompts as a welcome grid:** (#59) while the chat is empty, a welcome message with the five examples as a 3-column button grid in the main area (like weaviate-magic-chat); cleared as soon as a turn starts; afterwards the examples sit in the sidebar (the demo walkthrough clicks them mid-conversation); docs updated (2026-10-19)
- [x] **7.13 Search limit per question:** (#60) a broad question ("Welche Prüfidentifikatoren gibt es für UTILMD") searched six times and hit `MAX_STEPS = 12` without an answer; `ToolCallLimitMiddleware` now caps `search_kb` per turn and the model answers from what it found (prompt rule: say a broad list may be incomplete); sidebar slider **Searches per question** 1–8, default 4; `MAX_STEPS` 12 → 40; a stopped turn is logged as `stopped` (2026-10-19)
- [x] **7.14 Tooltips for the retrieval controls:** (#61) the four switches and **Passages per search** get a `help=` tooltip (on/off effect, cost), matching default-settings › The four retrieval switches (2026-10-19)
- [x] **7.15 Prompt inspector:** (#63) sidebar switch **Show prompt inspector** (off by default); per answer, every chat-model call's messages as sent and its reply; `PromptTrace` callback in `src/observability.py`; session only, never logged or exported; tested by the user and merged (2026-10-19)
- [x] **7.16 New conversation without a reload:** (#64) sidebar button under **Export**: clears history, usage and a pending example, new log session id; keeps the settings and the rate limiter (2026-10-19)
- [x] **7.17 Helper tokens and the switches end to end:** (#65) the rewriter's tokens were missing from the cost and the prompt inspector (a streamed structured-output call inside the agent ends without usage); the helper no longer streams (`disable_streaming`); default-settings › The four retrieval switches › End to end: the Z29 question through the full agent with each switch off, two runs each (system prompt and first call never change; only the passages and the answer's detail do) (2026-10-19)
- [x] **7.18 Supported queries:** (#66) `docs/supported-queries.md`: 16 query types, 36 variations (message type, ID kind, process) with two English example prompts each; ID examples checked against `check_id`; demo files linked; README › Documentation indexes it (2026-10-20)

---

## Architecture

```
┌────────────────────────── Streamlit UI (app.py) ──────────────────────────┐
│ chat · sources panel · tool cards · RAG-step view · sidebar (toggles, cost)│
└──────────────────────────────────┬────────────────────────────────────────┘
                       ┌───────────▼───────────┐
                       │  Input guard          │  validation, length limits,
                       │  (security/)          │  prompt-injection screening
                       └───────────┬───────────┘
                       ┌───────────▼───────────┐
                       │  Agent (create_agent) │  OpenRouter chat model
                       └──┬──────┬──────┬────┬─┘
                          │      │      │    │
                   search_kb  explain_  validate_  calc_
                   (rag/)     edifact   id         deadline   (tools/)
                          │
        multi-query → self-query filter → BM25 + vector → RRF → threshold
                          │
                   Chroma + BM25 index  ← ingest: load → clean → chunk → embed
```

### Proposed layout

```
sprint2_project/
├── app.py                  # Streamlit entry point (UI only)
├── src/
│   ├── config.py           # settings from .env (pydantic-settings)
│   ├── llm.py              # OpenRouter ChatOpenAI factory
│   ├── agent.py            # agent, system prompt, tool registry
│   ├── rag/                # ingest.py, retriever.py, search_tool.py
│   ├── tools/              # edifact.py, ids.py, deadlines.py
│   ├── security/           # validation.py, injection.py
│   └── observability.py    # logging, token & cost tracking
├── data/raw/               # source documents + SOURCES.md (gitignored)
├── data/vectorstore/       # Chroma DB (gitignored)
├── eval/                   # RAGAs (stretch)
├── tests/
└── .env.example
```

---

## Decisions

| Topic | Decision | Reason |
|---|---|---|
| UI framework | Streamlit | user choice |
| LLM gateway | OpenRouter via `langchain-openai` | course requirement |
| Domain | E1, the MaKo Copilot: German metering and market-communication assistant (2026-10-13) | strongest founder moat (ex-CTO of an MSB), professional users, lower liability, demo-able tools; see [domain-options.md](docs/ideation/domain-options.md) |
| Target user | MaKo clerks at MSBs and DSOs (2026-10-13) | largest group doing repetitive, painful lookups; clearest per-seat willingness to pay |
| Language | Bilingual answers (question's language, DE or EN, keeping German MaKo terms), English UI, German KB (2026-10-13) | real users work in German; reviewers read English; counts toward the multi-language hard optional task |
| KB sources | Public only: BNetzA determinations (GPKE/WiM/MaBiS), EDI@Energy MIG/AHB (UTILMD, MSCONS, APERAK; current release), MsbG; private local KB, licences in `data/raw/SOURCES.md` (2026-10-13) | founder has no documents of their own; demo/eval messages are synthetic |
| Scope and budget | Course only; ~5 working days of effort (estimate, not a calendar). Optional tasks: injection protection + token/cost display (medium), hybrid search + multi-language (hard); stretch: RAGAs (2026-10-13) | keeps the effort within the budget |
| Agent architecture | Option A: one `create_agent` with `search_kb` (multi-query → metadata filter → hybrid BM25+vector → RRF, returns intermediate steps to the UI) + 3 domain tools (2026-10-13) | least code, fits the budget; options in `selected-domain.md` |
| Tools (MVP) | (1) EDIFACT/APERAK explainer, (2) MaLo/MeLo-ID validator, (3) process-deadline calculator, plus retrieval as a tool (2026-10-13) | fit the clerk persona; 2 and 3 are deterministic and testable; 1 combines RAG with tool calling for the demo |
| EDI@Energy licence (D0) | Use the PDFs locally for the course only: not in git, cited in every answer, licence caveat in the README; written permission from BDEW / Energie Codes und Services GmbH before any commercial use (2026-10-13). **Revised 2026-10-16 (user decision):** for the course, the passages may be embedded via OpenRouter, but only through providers on its zero-data-retention list, pinned in code (Nebius, DeepInfra; `allow_fallbacks: false`, `data_collection: deny`), and the code rejects a response from any other host. Storage stays local, nothing in git, and no commercial use without BDEW permission. | bdew-mako.de forbids reuse in own products without permission; the docs are essential for clerks |
| Chat model (D2) | `openai/gpt-6-luna` via OpenRouter for both helper calls (multi-query, injection check) and answers, as two separate `.env` settings (`HELPER_MODEL`, `ANSWER_MODEL`) (2026-10-13; first choice `anthropic/claude-haiku-5.5` is blocked by the course key's guardrail, verified by test call) | $0.10/$0.50 per 1M tokens (≈ $0.002 per turn); German tool call verified (1.3 s); key budget $15 with $13.60 left; allowed upgrades for the answer model: `anthropic/claude-haiku-4.5`, `anthropic/claude-sonnet-5.5` |
| Embeddings (D1) | Local `intfloat/multilingual-e5-base` via sentence-transformers (2026-10-13). **Switched 2026-10-16 (6.7, user decision):** `qwen/qwen3-embedding-8b` via OpenRouter; e5 stays as the local fallback (`EMBEDDING_MODEL`), each model in its own Chroma collection. | free, offline, strong German; licensed text stays local (fits D0); exact codes handled by BM25. Switched 2026-10-16 after the low-memory kills, once D0 allowed zero-retention providers; reasons, measurements and costs in the [embedding-model decision](docs/embedding-model-decision.md) |
| Chunking (D3) | `pymupdf4llm` PDF → Markdown, split at headings (`MarkdownHeaderTextSplitter`), cap at 1,400 characters / 200 overlap (`RecursiveCharacterTextSplitter`; e5's input limit is 512 tokens, so the earlier ~1,000-token target would have been truncated), chunk text prefixed with "title › heading path"; metadata = manifest fields (`doc_type`, `message_type`, `format_version`, `valid_from`, `source_url`) from `data/raw/manifest.yaml` + `section` + `page` (2026-10-13) | tables stay readable; the heading prefix helps BM25 and embeddings; PyMuPDF is AGPL (fine for the course, revisit for commercial use) |
| `search_kb` contract (D4) | Agent fills optional filter args (`message_type`, `doc_type`, `format_version`) in its tool call; sidebar toggles passed as runtime config; returns numbered, delimited chunks to the LLM and the full result (queries, filters, scores) as an artifact (`content_and_artifact`); retries once without filters on zero hits (2026-10-13) | no extra LLM call; filters visible in the tool card; fallback limits bad-filter damage |
| EDIFACT explainer (D5) | Option a: generic tokenizer (UNA, `?` release char) + structural checks (UNH/UNT count, UNB/UNZ reference, envelope, message type/version, DTM formats) + ~30-segment dictionary for UTILMD/MSCONS/APERAK; APERAK `ERC`/`RFF` extracted so the agent looks up the rule via `search_kb` (2026-10-13). Possible extensions: (b) Prüfidentifikator-specific AHB rule checks; (c) LLM interpretation for segments outside the dictionary | deterministic and testable; tool says *what*, RAG says *which rule* |
| Deadline calculator (D6) | GPKE electricity non-EEG (Lieferbeginn incl. reply times, Lieferende, Kündigung answer, MaLo-ID lookup) + WiM electricity metering-operator change (15th/7th WT before, NB answer 5th WT after, ±9 WT corridor); working day = not Sat/Sun/24.12/31.12/holiday in any Bundesland (verified union of all 16 states hard-coded in `src/tools/mako_calendar.py`; `holidays` as dev dependency only, cross-checked by a test for the next five years — option a, 2026-10-13); rules as a cited data table; unsupported processes refused (2026-10-13). All deadlines verified from page images; the 23-row rule table and test cases are in [deadline verification](docs/research/2026-10-13-1552-deadline-verification.md) | covers both supplier-switch and the MSB clerk's own core process; EEG variants left out |
| ID validator | Per research: MaLo 11 digits with BDEW check digit (not Luhn); other 11-char IDs with letters → ASCII; MeLo length 33 + charset only (2026-10-13) | MeLo structure sits in a paid VDE standard |
| UI layout (D7) | Layout A: chat with inline expanders under each answer (RAG steps, sources, tool cards with args/result/duration); sidebar with RAG toggles, `k`, token/cost metrics and example prompts; `st.status` during long steps (2026-10-13) | native Streamlit, least effort, every turn keeps its evidence; mockups in `.superpowers/brainstorm/` |
| Security (D8) | Heuristic injection patterns (DE + EN) + LLM classifier (helper model) on every user message (EDIFACT pastes skip the classifier); input validation (empty, 4k chars / 20k for EDIFACT, control chars, per-session rate limit); retrieved text and pastes delimited as untrusted; disclaimer + off-topic refusal; friendly error mapping; agent iteration cap; no secrets in logs (2026-10-13) | clearly meets the prompt-injection medium optional; catches paraphrases; testable with an adversarial list |
| Testing (D9) | pytest + TDD; offline unit tests (tools with source examples, security, retriever on a fixture KB, fake LLMs); plus a live suite (`@pytest.mark.live`, skipped by default) of ~10 golden questions checking tool choice and cited source, and adversarial prompts against the real classifier (2026-10-13) | repeatable end-to-end evidence for cents per run; doubles as the demo script; RAGAs stays stretch |
| EDIFACT samples (D10) | Copy 3–5 fixtures from `hupe1980/mako` (`crates/edi-energy/tests/fixtures/`, MIT, with its `LICENSE-MIT`) into `tests/fixtures/edifact/`; derive negative cases and APERAK Z-code variants by editing copies; write own demo messages with fake IDs (2026-10-13) | only licence-compatible source of complete messages for the current release; see [sample research](docs/research/2026-10-13-1316-edifact-sample-messages.md) |
| Reference project | [hupe1980/mako](https://github.com/hupe1980/mako) (Rust, MIT/Apache-2.0) is the reference for the whole dev process, not only sample messages: cross-check parser, deadline, process and AHB-check logic against its crates before planning or building each domain feature (how: `CLAUDE.md` › Reference project) (2026-10-13) | user choice; a maintained, licence-compatible end-to-end MaKo implementation for the current release |
| Retrieval thresholds | `retrieval_min_score = 0.75` (cosine noise floor), `retrieval_min_grade = 0.9` (Jev rubric 0–3) (calibrated 2026-10-13 on the real KB) **Qwen (6.7, 2026-10-16):** `retrieval_min_score = 0.5`; top-1 cosine of the 15 golden questions 0.64–0.83, of 6 off-topic questions 0.31–0.49 (gap +0.15), so Qwen separates where e5 overlapped; Jev stays the relevance filter. | e5 cosine is compressed: relevant 0.84–0.89, off-topic 0.75–0.83 ('Wie backe ich Brot?' 0.80 beat an English MaKo question), so cosine cannot separate; Jev grades off-topic passages 0.00 and on-topic ≥ ~1 (Z29 definitions 2.98–2.99). 1.5 would have dropped every passage for the Lieferbeginn deadline question (grades 0.96–1.65) |
| Chunk size (supersedes D3's character cap) | ≤ 400 e5 tokens per chunk body, 60 overlap, prefix ≤ 200 chars; 7,268 chunks, max 469 tokens (2026-10-13); 5,884 chunks with chunker v4, after the HTML tags were removed (#46, 2026-10-14); 6,303 with chunker v6, one chunk per process-table step (#48, 2026-10-15); 6,294 with chunker v7, split words joined (#50, 2026-10-15) | with 1,400 characters, 2,177 of 4,292 chunks exceeded e5's 512-token limit (Markdown tables tokenize densely) and were silently truncated |
| Decision model (D11) | Jev (`typesafe/jev-1.13` via OpenRouter, `langchain-typesafe` pinned, `DECISION_MODEL` setting) for (1) the input guard: injection `Noul` + topic `Choice` in one request, replacing the LLM classifier of D8; (2) relevance grading: one `Score` per retrieved passage in one request, replacing the fixed cosine threshold (2026-10-13) | spike: 0.4–1.2 s, ≈ $0.04 per 1M input tokens; injection 0.99 vs 0.02–0.03 on normal questions; typed probabilities instead of parsed text; strengthens the advanced-RAG story (corrective RAG). Thresholds must be calibrated and re-tuned if the model changes |
| Guard thresholds | `guard_injection_threshold = 0.5`, `guard_off_topic_threshold = 0.7` (calibrated 2026-10-14 on `tests/security_prompts.py`) | Jev injection: legitimate ≤ 0.07 (near-misses "ignoriert", "System", "Anweisungen" included), attacks ≥ 0.91 (all 4 paraphrased attacks caught by Jev alone); off-topic: legitimate ≤ 0.37 ("And in English please?" follow-up), off-topic 1.00; a re-run after the review fix measured that follow-up at 0.51, so watch this margin |
| Input guard details | (1) fail open to the heuristics when Jev errors, with a visible note; (2) topic `Choice` has a `smalltalk` label, only `off_topic` refuses; (3) the previous user question goes into the guard state; (4) superseded by the Phase 5 review (C1): the injection `Noul` is always asked, Jev sees the paste (cut to its first 500 characters), and the heuristics run on the whole message; (5) EDIFACT detected anywhere in the message, but only with ≥ 3 real segments (`edifact_part`), so a bare `UNB+` cannot claim the 20,000-character limit; prose around it ≤ 4,000 characters (2026-10-14, Phase 5 plan deviations, approved) | a provider hiccup shouldn't block every question; greetings and follow-ups must not be refused; a `UNB+` prefix must not bypass the check; clerks paste with a sentence in front |
| RAGAs setup (6.1) | Two steps: `eval/collect.py` in the app env (real agent, gitignored samples) and `eval/score.py` in an isolated uv project (`eval/pyproject.toml`); ragas 0.4.3 collections API; German few-shot adaptation; the disclaimer is removed before judging; refusals skip answer relevancy; no-search samples skip context metrics (2026-10-14) | ragas would downgrade `openai` 3.29 → 3.3 in the app lock; licensed passages must not be committed; the disclaimer scored a correct answer 0.33 |
| RAGAs results (6.1, 6.4) | Baseline: faithfulness 0.90, answer relevancy 0.93, context precision 0.68, context recall 0.97. After three answer-discipline prompt rules (#47): 0.98 / 0.93 / 0.71 / 0.97, fully supported answers 11 → 14 of 15. Cold run ≈ $2 judge cost (2026-10-14) | baseline found a wrong answer (retrieval miss on a GPKE table row + model contradicted the source), added "unverzüglich", wrong ÜT, wrong answer language; the rules removed the contradiction and the language error; see `docs/evaluation.md` |
| RAGAs results (7.8) | After row-level chunks (#48): faithfulness 1.00, answer relevancy 0.94, context precision 0.65, context recall 1.00; all 15 answers fully supported. Judge $1.15 (2026-10-15) | the retrieval miss is fixed (`gpke-lfa-schweigen` recall 0.50 → 1.00); precision rose on 6 questions and fell on 7, because neighbouring steps of one table now look alike and rank above the step the question names |
| Ranking (6.5) | B + C: Jev grades a wider fused candidate pool (≈ 15) and the best k are kept sorted by grade, plus at most 1–2 pieces per process step; rejected for now: a local cross-encoder (D: ~0.5–1 GB more on a memory-tight laptop, slower answers) (user choice, 2026-10-15) | Jev already ranks well but is only used as a filter: it graded the `gpke-lfa-schweigen` rule chunk 2.98/3, the highest, yet it was listed 5th; the Lieferbeginn deadline chunk ranks 15th by vector for its question, outside the k = 6 cut; long steps (GPKE Nr. 1, 11 pieces) flood the top k |
| Ranking details (6.5) | Pool 15 (at least k, at most 32 = Jev's limit), each list fetched 2 × pool deep when grading; ties keep the RRF order; cap 2 pieces per step (file + section + `Nr. N · …` head line parsed from the text, so no re-ingest); the cap applies without grading too; a grader error falls back to the fusion without grading (lists cut to 2 × k, as with the toggle off; final review finding) (2026-10-15) | both target chunks rank first in the retrieval check with cap 2, so 1 was not needed; the cap also fixes flooding when Jev is off; search takes ≈ 3–9 s with grading 15 passages |
| RAGAs results (6.5, 7.9) | After reranking: 0.90 / 0.94 / 0.81 / 0.93 (judge $0.83); after the split-word fix: faithfulness 0.92, answer relevancy 0.94, context precision 0.83, context recall 0.93 (judge $0.90) (2026-10-15) | precision target met; recall missed on `wim-geraeteuebernahme-angebot`: its passage is vector rank 30–35 and drops out of the 15 candidates when broad rewrites dominate the fusion; Jev then promotes a neighbouring step's similar rule, so the answer is wrong. Decided with the user beforehand: document, no further tuning |
| RAGAs results (6.6) | After the candidate-pool fix (#51, run `20261016-074049`, e5): faithfulness 0.94, answer relevancy 0.93, context precision 0.89, context recall 1.00; 12 of 15 fully supported; judge $0.80 (2026-10-16) | `wim-geraeteuebernahme-angebot` 0 → 1.00; all #49 goals met. This run is the e5 baseline for the Qwen switch (6.7) |
| RAGAs results (6.7) | After the switch to Qwen embeddings (run `20261016-091922`): faithfulness 0.93, answer relevancy 0.86, context precision 0.91, context recall 1.00; 12 of 15 fully supported; judge $0.81 (2026-10-16) | all success criteria against the e5 run met. Answer relevancy is computed with the app's embeddings, so its scale changed: a re-score of the same answers with e5 embeddings (not committed; judgements cached, so it cost nothing) gave 0.93. Slower: collecting the 15 answers took 453 s instead of 168 s (about 30 s instead of 11 s per question, `collect_seconds` in the result files); the ingest took 67 min (not faster than e5) |
| Process-table chunking (7.8) | Tables whose header starts `Nr.`, `Aktion`, `Frist` (empty header cells tolerated) are reassembled cell by cell across continuation lines, repeated headers and page breaks; one chunk per step, every piece headed `Nr. N · Aktion · Frist: …`; a deadline longer than the 300-character head line opens the body in full instead; other tables unchanged (2026-10-15) | the GPKE rule "silence counts as confirmation" sat in a chunk without its step and deadline; v5 cut the head line and lost the regular deadline of 28 GPKE steps, so a deadline cell is never cut (only an action name over 300 characters would be; none is) |
| RAGAs judge (6.1) | `anthropic/claude-sonnet-5.5` via OpenRouter as the judge; local e5 for answer-relevancy embeddings (2026-10-14, user approved) | a different model family from the answer model (`gpt-6-luna`), so no self-preference bias; strong at claim-by-claim checks of German regulatory text; already verified with the course key; ~$0.30–0.60 per run. Rejected: Opus 4.7 (advanced tier only, ~5× cost), Gemini Flash (weaker), GPT models (same family) |
| Model switcher (6.3) | Sidebar switch for the answer model only: `openai/gpt-6-luna` (default), `anthropic/claude-haiku-4.5`, `anthropic/claude-sonnet-5.5`; helper and Jev stay fixed (2026-10-14) | their prompts and thresholds were tuned for them; live check: all three answer with the right tool, $0.0005 / $0.0088 / $0.0226 per ID-check question |
| Fallback answer model (7.10) | `ANSWER_FALLBACK_MODEL = anthropic/claude-haiku-4.5`, tried automatically when the answer model is blocked or withdrawn (OpenRouter 403, 404, or 400 for an unknown model) before anything was streamed; if the selected model is the fallback, the default takes its place; the answer names the switch; every model in a fallback order must have a price (test) (2026-10-19, #55) | Sprint 1 review: name a fallback and its price, and keep the flow working when a reseller withdraws a model. Another provider family than the default, so one provider's outage or guardrail change does not hit both; ≈ $0.009 vs ≈ $0.0005 per question (Decisions › Model switcher); verified with the course key by a live test. Not retried: rate limits, timeouts, credits, server errors |
| Search limit (7.13) | `search_kb` at most `max_searches` times per turn (sidebar 1–8, default 4) via `ToolCallLimitMiddleware(exit_behavior="continue")`; then the model answers from the passages it has. `MAX_STEPS` 12 → 40 as the loop safety net (2026-10-19, user asked for the limit to be configurable in the UI) | the step limit alone threw the whole answer away after ~100 s; raising it alone only moves that cliff. Default 4: answered turns in the log used at most 3. Not a course requirement; it serves "proper error handling" |
| Vector store | Chroma (persistent, local) | simple and supports metadata filtering |
| Dev workflow | superpowers + mattpocock-skills + langchain-skills | skill-per-phase map in `CLAUDE.md` |

## Deferred review findings

Minor findings from the milestone reviews that are still open (the fixed ones are in git history):
- **Later, guard (Phase 5 review minors):** the guard's fail-open catches every exception and the log records only `error: true` (M2); over-long rejects don't count toward the rate limit (M6, by design, in the README). M1, M3, M4 and M5 were fixed in 7.6.
- **Later, KB quality:** fixed in 7.8 (row-level chunks) and 6.5 (reranking); one passage that only BM25 finds can still miss the candidate pool (`wim-geraeteuebernahme-angebot`). The heading "UTILMD- Nachrichtenbeschreibung" (1,240 chunk prefixes) and about 15 other prose splits remain, because they come from heading or line joins, not `<br>` (7.9). Tables whose `Nr.` and `Aktion` header cells were merged by the extraction (one in WiM, p. 45) and picture-text blocks are still chunked as plain text.
- **Later, 7.10 review minors:** the "At 1.00" column in the judge spread counts ≥ 0.995 (answer relevancy's two are 0.998); `eval.judge_spread` prints `×` badly on a cp1252 console; when the fallback also fails, the streamed note says "answered with X" just before the error (the stored message is right); `turns.jsonl` has no `fallback`/`answer_model` field; an empty `ANSWER_FALLBACK_MODEL` retries the default; an unpriced fallback set in `.env` makes the turn's cost unknown, and the price test only covers defaults; no test for "no retry after streamed text" (same flag as after a tool) or for the guard catching an SDK-swallowed error at teardown; the live fallback test compares the model name literally.
- **Later, 6.7 review minors:** the provider check compares display names exactly, and DeepInfra's name is unverified live (a rename fails closed, so searches drop to BM25); error texts for a blocked model don't name `EMBEDDING_MODEL`; a hung provider can stall a search for up to ≈ 4 × 60 s; `index_state.json` is shared by all collections, so switching back to e5 re-embeds everything and a file removed from the manifest on one model can linger in the other model's collection; the 0.50 floor was calibrated on top-1 scores only; tests don't exercise a real `openai.APIConnectionError`, `open_store` picking the per-model collection, or `model_extra=None`; `open_store(settings, embeddings=X)` without `persist_dir` opens `mako_kb`.
- **Later, found 2026-10-19 while documenting the retrieval switches:** with Hybrid search off and a failed embedding call, the search falls back to BM25 (#53) but **RAG steps** still says "BM25: off" (`render_rag_steps` reads `steps.hybrid`, not whether BM25 ran).
- **Later, 6.5 review minors:** `steps.candidates` means the pool size with grading but the whole fused list without; no test for the filter fallback combined with grading; the RAG-steps line shows empty values when every candidate is below the threshold; three overlapping chunker-version tests; `Zähl-<br>/Messwerte` keeps a space.
- **Later, Phase 6 review minors:** no export test with a pasted EDIFACT message; the export is rebuilt on every rerun. (Error texts now name the sidebar switch, and the export no longer copies tool text for failed calls.)
- **Later, final review minors (Phase 7):** the first question without an ingest loads e5 (~1 GB) before the empty-KB check (M1); ingest prints nothing until it finishes (M2); the chunk tokenizer is hard-coded (M3; the fingerprint part was fixed in #52); Jev output is priced at 0, so the shown cost is a floor (M5); M6 (no stored reply after a pre-stream failure or empty KB) was fixed in Phase 6.

## Later (out of course scope)

- The advanced-tier rerankers `cohere/rerank-4-pro`/`-fast` could take Jev's ranking role (not available to the basic-tier key; see the [research](docs/research/2026-10-16-0909-openrouter-embeddings.md))
- Embed all queries of one search in a single API call, and give query embeddings a shorter timeout than the ingest (6.7 review minors)

- Pilot users (3–5 companies) and market sizing
- UI: tools playground tab and help/glossary tab (D7 option C)
- §30 MsbG price-cap calculator; load-profile analysis
- Deadline calculator: EEG variants, gas processes (GeLi Gas, WiM Gas)
- EDIFACT explainer extensions: Prüfidentifikator-specific AHB rule checks (D5 b); LLM interpretation of segments outside the dictionary (D5 c)
- Automated KB updates on new EDI@Energy releases
- **Format-release selection** (needed before a second EDI@Energy release enters the KB): a release table in code, the applicable release resolved from a date in the question, a pasted message's UNH version or today's date, `search_kb` filtering on it by default, the release named in the answer and RAG steps. Design, the interim rule (replace the old release rather than adding the new one) and procedures for rule, calendar, model, embedding and library updates: [how to handle future updates](docs/how-to-handle-future-updates.md)
- API for message validation in pipelines

## Risks

- **EDI@Energy licence:** the PDFs are free to download but have no licence; bdew-mako.de forbids reuse in own products without permission. For the course: local only, not in git, cited (see D0). Before any commercial use: written permission from BDEW / Energie Codes und Services GmbH
- **Effort overrun:** Phase 6 is stretch-only; cut stretch items before core ones
- **Hallucination outside the KB:** strict system prompt, score threshold, "I don't know" fallback
- **Cost blow-up from multi-query + agent loops:** cap agent iterations; show cost per turn
- **Streamlit reruns reloading the vector store:** `st.cache_resource`
- **Wrong domain rules in tools** (check digits, deadlines): implement only from verified research, with unit tests citing the source
- **Low memory kills long background jobs (dev environment).** With e5, every job that loads the model and the Chroma store held ≈ 1–2 GB of RAM (estimate; the e5 weights alone are 1.1 GB). With Qwen (6.7), the ingest's Python worker still held ≈ 950 MB (measured with `tasklist`, 2026-10-16), from PDF extraction, the chunk tokenizer, all chunks in memory and Chroma. The affected jobs: the ingest, `eval.check_retrieval`, `eval.collect`, the live tests (`pytest -m live`) and the app.
  - **The mechanism:** when the laptop runs critically low on memory while the Claude Code session is idle, Claude Code stops its *background* shell commands. It never restarts them on its own.
  - **A Bash call that exceeds its 2–10 minute timeout is moved to the background automatically**, so a long foreground job can end up a background job and be reaped too. Slow OpenRouter/TypeSafe responses make this more likely: one retrieval-check search took 150 s on 2026-10-15.
  - **When it happened:**

    | When | Task | Job | How it ran | Outcome |
    |---|---|---|---|---|
    | 2026-10-14/15 | 7.8 re-ingests (chunker v5/v6) | `python -m src.rag.ingest`, ≈ 1 h | background shell | killed twice (recorded in commit `da4146b`) |
    | 2026-10-15 | 7.9 re-ingest (chunker v7) | same | detached (`Start-Process`) | survived, 6,294 chunks |
    | 2026-10-15 | 6.5 / 7.9 checks | live tests (4–10 min), `eval.collect`, `eval.score` | foreground | survived |
    | 2026-10-15 | 6.6 Task 3 (#51) | `eval.check_retrieval` on 3 questions | foreground, moved to background after the 10-min timeout | killed while idle; no result |
    | 2026-10-16 | 6.7 Task 1 (e5 baseline, #51) | retrieval check → live tests → `eval.collect` → `eval.score`, about 10 min in total | one detached PowerShell script, one job at a time | survived, all four steps |
    | 2026-10-16 | smoke run | the app on port 8502 + a headless Edge driven by Playwright, ≈ 5 min | both detached | survived. Port 8501 was held by another Streamlit app of the user's ("Interview Prep Coach"), still running in the background and holding memory too |
    | 2026-10-16 | 6.7 Task 6 (#54) | Qwen re-ingest, 67 min | detached | survived (6,294 chunks); the small background *watcher* shell waiting on it was killed while idle, and a status check took over 2 min (the laptop was swapping) |
  - **How to run heavy jobs:**
    - Start the ingest and other jobs over ~5 minutes as a detached process (PowerShell `Start-Process uv -ArgumentList run,python,-m,<module> -RedirectStandardOutput <log> -PassThru`), log to a file and watch the PID.
    - Run one model-loading job at a time; don't run the app next to an ingest or eval.
    - Close memory-heavy apps first, including Streamlit apps from other projects left running in the background (check with `Get-NetTCPConnection -LocalPort 8501,8502 -State Listen`).
    - Optional: start Claude Code with `CLAUDE_CODE_DISABLE_BG_SHELL_PRESSURE_REAP=1` to turn the reaper off (at the risk of the laptop swapping).
    - A killed *watcher* is harmless: the detached job keeps running. Check its PID and log instead of restarting it.
  - **Done (6.7, 2026-10-16): embeddings moved to OpenRouter** (`qwen/qwen3-embedding-8b`, zero-retention providers; see [embedding-model decision](docs/embedding-model-decision.md)). Searches, the app and the evaluation no longer load e5. **The ingest stays heavy:** it took 67 min with Qwen, as long as with e5, so PDF extraction and chunking, not embedding, dominate its time; its worker still held ≈ 950 MB.
