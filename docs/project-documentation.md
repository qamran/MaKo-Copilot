# Project Documentation — MaKo Copilot

> Keep this document current. Update it in the same change as any feature, scope or decision change.
> Technical details (files, functions, configuration) live in [technical-documentation.md](technical-documentation.md).

**Course:** AI Engineering — Sprint 2 (RAG and tool calling)
**Repository:** https://github.com/TuringCollegeSubmissions/qshahz-AE.AFA.updated0209.2.5
**Brief:** [task-description.md](../task-description.md)
**Last updated:** 2026-10-19

## 1. Overview

A Streamlit chatbot for clerks (*MaKo-Sachbearbeiter*) at German metering point operators (MSB) and network operators (NB). It answers questions about electricity market communication (MaKo) from the official rules, with `[n]` citations to the source passage. It also has three deterministic tools: a check-digit validator for market IDs, a deadline calculator on the MaKo working-day calendar, and an explainer for pasted EDIFACT messages (UTILMD, MSCONS, APERAK).

It is built with LangChain (`create_agent`), OpenRouter for every model call, and a Chroma + BM25 knowledge base of 12 public documents (6,294 chunks). German MaKo terms are explained in the glossary [CONTEXT.md](../CONTEXT.md).

### Solution type

**Own use case: a domain assistant for German energy-market communication.** The brief lists example bots and invites your own. The MaKo Copilot is its own domain; it is closest to the *Technical Documentation Assistant* (the EDI@Energy message guides) and the *Legal Research Assistant* (the BNetzA determinations and the MsbG), but it gives operational help, not legal advice. The domain was chosen from scored options in [selected-domain.md](ideation/selected-domain.md): the founder was main developer and later CTO of a metering point operator, and the users are professionals.

| Part | What it does |
|---|---|
| Knowledge base | BNetzA determinations (GPKE, WiM, MaBiS), EDI@Energy guides (UTILMD, MSCONS, APERAK AHB/MIG, Prüfidentifikatoren), MsbG; German only |
| Advanced RAG | query rewriting (multi-query), metadata filters filled by the agent, hybrid BM25 + vector search with RRF, Jev relevance grading and reranking |
| Tools | `search_kb`, `validate_id`, `calc_deadline`, `explain_edifact` |
| Security | input validation, rate limit, DE/EN pattern rules + Jev injection and topic check, retrieved text and pastes delimited as untrusted data |

## 2. Goals

From the [design spec](superpowers/specs/2026-10-13-mako-copilot-design.md) §1:
- A clerk asks in German or English and gets an answer in the same language, with **Fundstellen** that point to the right passage.
- Each domain tool can be triggered from chat, and its call shows in the UI with arguments, result and duration.
- The sidebar toggles for the retrieval steps visibly change the retrieved passages.
- Injection attempts are refused, and errors show as friendly messages, never as tracebacks.
- Meet every core requirement of the brief, plus at least 2 medium and 1 hard optional task.

**Non-goals:** gas processes, EEG deadline variants, Prüfidentifikator-specific AHB rule checks, user accounts, automated KB updates, commercial use of EDI@Energy content.

## 3. Users

| User | Needs |
|---|---|
| **MaKo clerk** at an MSB or NB (end user) | Quick, cited answers on processes, deadlines and messages; check an ID; work out a deadline; understand why a message was rejected. Works in German. |
| **Developer / reviewer** | See how each answer was produced (queries, filters, grades, tool calls), switch retrieval steps and the answer model, see tokens and cost. Reads English. |

## 4. Features

### User flow

1. **Ask or paste.** Type a question in German or English, paste an EDIFACT message (with or without a question in front), or click one of five example buttons (a grid under the welcome message while the chat is empty, then **Try an example** in the sidebar). An example takes the same path as typed input.
2. **Input checks.** Empty input is ignored; text over 4,000 characters (20,000 for an EDIFACT paste) is rejected; invisible characters are stripped; at most 20 messages per 5 minutes per session.
3. **Input guard.** DE/EN pattern rules plus one Jev request: is this an injection attempt, and is it on topic? Injections and off-topic questions get a friendly refusal and never reach the agent's history. Greetings and short follow-ups are allowed. If Jev is unreachable, the pattern rules decide alone, and the answer says so.
4. **Agent.** The answer model picks the tools:
   - `search_kb`: searches the knowledge base (see below) and returns numbered passages;
   - `validate_id`: MaLo-ID check digit (BDEW, not Luhn), other 11-character IDs, MeLo-ID length and charset;
   - `calc_deadline`: 23 GPKE/WiM deadline rules on the MaKo working-day calendar; unsupported cases are refused, never guessed;
   - `explain_edifact`: tokenizes a message, labels segments, checks the structure and extracts APERAK error codes, which the agent then looks up with `search_kb`.
5. **Answer.** Streamed in the question's language, with `[n]` citations and a closing line that this is operational help, not legal advice, and the cited PDF is binding. If the answer model is blocked or withdrawn, the app retries once with a fallback model and names the switch above the answer.

**How `search_kb` works:** the helper model rewrites the question into three German queries (so English questions find German passages); the agent fills `message_type`/`doc_type` filters, with a retry without filters on zero hits; BM25 and vector hits are fused with reciprocal rank fusion; Jev grades the top 15 fused candidates plus each list's top three hits, drops unrelated ones and keeps the best six by grade, with at most two pieces of one process step.

### Layout

One chat page with a sidebar (design decision D7, layout A).

- **Main area:** the chat. Under each answer, three expanders:
  - **Tool calls**: tool, input, result, duration (EDIFACT segments as a table);
  - **RAG steps**: rewritten queries, filters, hits per method, Jev grades, the per-step cap and the fusion ranks;
  - **Fundstellen**: `[n]` → document, section, page, score, grade, text.

  A caption under each answer shows its tokens, cost and models.
- **Progress:** a status line while a turn runs: "Checking input…", "Thinking…", "Running *tool*…", then "Done · *n* tool calls" or "Refused".
- **Sidebar, top to bottom:** the disclaimer; **Try an example**, once a conversation exists (on the empty chat the same buttons form a grid under the welcome message: MaLo question in German, APERAK Z29 in English, ID check, MSB change deadline, pasted APERAK); **Answer model** (`openai/gpt-6-luna`, `anthropic/claude-haiku-4.5`, `anthropic/claude-sonnet-5.5`); **Retrieval** toggles (query rewriting, metadata filters, hybrid search, Jev grading) a **Passages per search** slider (3–12) and a **Searches per question** slider (1–8, default 4); **Inspect** (the **Show prompt inspector** switch: per answer, what every model call was sent and returned, session only); **Usage** (session tokens and cost); **Export** (conversation as JSON or Markdown, once there is a conversation) and **New conversation** (starts over without a reload; keeps the settings).

The values used when nothing is changed are listed in [default-settings.md](default-settings.md). The [demo walkthrough](demo-walkthrough.md) shows each feature step by step; screenshots are in `docs/screenshots/`.

## 5. Requirements tracker

Status: Done · Partial · Not done (the same words as the requirements map).

Where each requirement is implemented and where to see it: [requirements-map.md](requirements-map.md).

### Core

| # | Requirement | Status | Notes |
|---|---|---|---|
| 1 | RAG: knowledge base, embeddings, chunking, similarity search | Done | 12 public sources, 6,294 chunks; `qwen/qwen3-embedding-8b` via OpenRouter; heading-based chunks of at most 400 tokens, one chunk per process-table step. |
| 2 | At least 3 tool calls | Done | `validate_id`, `calc_deadline`, `explain_edifact`, plus `search_kb`. |
| 3 | Domain specialisation and security | Done | MaKo domain, domain system prompt, input guard, delimited untrusted text, disclaimer. |
| 4 | LangChain + OpenRouter, error handling, input validation | Done | Friendly error per failure type; a fallback on every model call. |
| 5 | UI: sources, tool results, progress | Done | Three expanders per answer; `st.status` progress line. |

### Optional

| Level | Task | Status |
|---|---|---|
| Easy | Conversation history and export | Done |
| Easy | Visualisation of the RAG process | Done |
| Easy | Source citations | Done |
| Easy | Interactive help (example prompts) | Done |
| Medium | Multi-model support | Done |
| Medium | Prompt-injection protection | Done |
| Medium | Token usage and costs | Done |
| Medium | Logging and monitoring | Done |
| Medium | Export in several formats | Partial (JSON, Markdown; no PDF or CSV) |
| Medium | Rate limiting and API key management | Partial (per browser session; key only in `.env`) |
| Medium | Visualisation of tool-call results | Partial (structured cards, no charts) |
| Medium | Real-time KB updates, authentication, remote MCP tools | Not done |
| Hard | Hybrid search | Done |
| Hard | Multi-language support | Done |
| Hard | Evaluation of the RAG system (RAGAs) | Done |
| Hard | A/B testing, automated KB updates, analytics dashboard, tools as MCP servers | Not done |

Count: all core requirements done; easy 4 of 4; medium 4 done and 3 partial; hard 3 of 7. Bonus target (at least 2 medium + 1 hard) met.

## 6. Decisions log

Condensed from the Decisions table in [dev-plan.md](../dev-plan.md#decisions), which has the full reasons and numbers. Newest first.

| Date | Decision | Reason |
|---|---|---|
| 2026-10-19 | **Fallback answer model** `anthropic/claude-haiku-4.5`, tried automatically when the answer model is blocked or withdrawn, before anything was streamed (#55) | Sprint 1 review: keep the flow working when a reseller withdraws a model. Another provider family; ≈ $0.009 vs ≈ $0.0005 per question. Rate limits, timeouts and server errors are not retried. |
| 2026-10-16 | **Embeddings via OpenRouter:** `qwen/qwen3-embedding-8b`, pinned to the zero-data-retention providers Nebius and DeepInfra; e5 stays as the local fallback (6.7) | Local e5 held about 1–2 GB of RAM, got long jobs killed, and its scores were too compressed for a threshold. Quality held (recall 1.00, precision 0.91); answers got slower. See [embedding-model-decision.md](embedding-model-decision.md). |
| 2026-10-16 | **Licence decision D0 revised:** passages may be embedded via OpenRouter, but only through the pinned zero-retention providers; the code refuses any other host | Needed for the Qwen switch. Storage stays local, nothing in git, no commercial use without BDEW permission. |
| 2026-10-16 | **Noise floor 0.50** for Qwen (was 0.75 for e5) | Qwen separates: golden questions 0.64–0.83, off-topic 0.31–0.49. Jev stays the relevance filter. |
| 2026-10-15 | **Each retrieval list's top 3 hits always reach Jev** (6.6, #51) | A passage only BM25 found was outvoted in the fusion; recall back to 1.00, precision 0.89. |
| 2026-10-15 | **Jev reranks** a wider pool (15) and keeps the best k by grade; **at most 2 pieces per process step** (6.5, #49). A local cross-encoder was rejected for now | Jev already graded the right passage highest but was only used as a filter. A cross-encoder needs ~0.5–1 GB more memory on a tight laptop. |
| 2026-10-15 | **Words split at a table-cell line break are joined** (chunker v7, #50) | About 2,600 words like "Geräteübernahme- angebot" could not be matched by BM25 or embeddings. |
| 2026-10-15 | **One chunk per process-table step**, headed "Nr. · Aktion · Frist"; a deadline cell is never cut (chunker v6, #48) | A GPKE rule sat in a chunk without its step and deadline (recall 0.50 on that question). |
| 2026-10-14 | **Answer-model switcher** in the sidebar (gpt-6-luna, claude-haiku-4.5, claude-sonnet-5.5); helper and Jev stay fixed (6.3) | Their prompts and thresholds were tuned for them. Live check: $0.0005 / $0.0088 / $0.0226 per ID-check question. |
| 2026-10-14 | **RAGAs judge** `anthropic/claude-sonnet-5.5`; scoring in an isolated uv project (6.1) | Another model family than the answer model, against self-preference. `ragas` would downgrade `openai` in the app's lock. |
| 2026-10-14 | **Guard thresholds:** injection 0.5, off-topic 0.7, calibrated on `tests/security_prompts.py` | Legitimate ≤ 0.07, attacks ≥ 0.91 on injection. The follow-up "And in English please?" measured 0.37, later 0.51, on off-topic: a margin to watch. |
| 2026-10-14 | **Guard details:** fail open to the pattern rules with a visible note; greetings allowed; the previous question in the guard's input; the injection question always asked, also for pastes; EDIFACT only with ≥ 3 real segments | Phase 5 review found that a `UNB+` prefix skipped the guard. A provider hiccup should not block every question. |
| 2026-10-13 | **Jev decision model** (`typesafe/jev-1.13`) for the input guard and relevance grading (D11); ~~LLM classifier with the helper model~~ (D8, superseded the same day) | Typed probabilities instead of parsed text; 0.4–1.2 s; grading replaced the cosine threshold. |
| 2026-10-13 | **Chunks ≤ 400 e5 tokens**; ~~1,400 characters~~ (D3, superseded the same day) | With 1,400 characters, 2,177 of 4,292 chunks exceeded e5's 512-token input and were silently cut. |
| 2026-10-13 | **Retrieval thresholds:** cosine as a noise floor only; Jev grade ≥ 0.9 on a 0–3 rubric | e5 cosine could not separate relevant (0.84–0.89) from off-topic (0.75–0.83). |
| 2026-10-13 | **hupe1980/mako** (Rust, MIT/Apache-2.0) as the reference implementation; EDIFACT test fixtures copied from it (D10) | A maintained, licence-compatible MaKo implementation to cross-check rules against. |
| 2026-10-13 | **Testing:** pytest and TDD; offline tests with fake models; an opt-in live suite (D9) | Repeatable end-to-end evidence for cents per run. |
| 2026-10-13 | **Security (D8):** input validation, DE/EN patterns, delimited untrusted text, disclaimer, off-topic refusal, friendly errors, agent step limit, no secrets in logs | Meets the prompt-injection medium task; testable with an adversarial list. |
| 2026-10-13 | **UI layout A** (D7): chat with expanders under each answer; sidebar with toggles, cost and examples | Native Streamlit, least effort, every turn keeps its evidence. |
| 2026-10-13 | **Deadline calculator** (D6): GPKE electricity (non-EEG) and WiM metering-operator change; working day = not a weekend, 24.12, 31.12 or a holiday in any state; unsupported processes refused | Covers the supplier switch and the MSB clerk's core process; rules verified from page images. |
| 2026-10-13 | **ID validator:** MaLo with the BDEW check digit (not Luhn); MeLo length and charset only | The MeLo structure sits in a paid VDE standard. |
| 2026-10-13 | **EDIFACT explainer** (D5): tokenizer, structure checks, segment dictionary; APERAK codes looked up via `search_kb` | Deterministic and testable: the tool says *what*, RAG says *which rule*. |
| 2026-10-13 | **`search_kb` contract** (D4): the agent fills filter arguments; the full result goes to the UI as an artifact; retry without filters on zero hits | No extra LLM call; filters visible in the UI. |
| 2026-10-13 | **Chunking** (D3): `pymupdf4llm` PDF → Markdown, split at headings, "title › heading path" prefix, manifest metadata | Tables stay readable; the prefix helps BM25 and embeddings. |
| 2026-10-13 | ~~**Embeddings** local `multilingual-e5-base`~~ (D1, superseded 2026-10-16 by Qwen) | Free, offline, strong German; licensed text stayed local. |
| 2026-10-13 | **Chat model** `openai/gpt-6-luna` for helper and answer calls (D2) | $0.10 / $0.50 per 1M tokens. The first choice, `anthropic/claude-haiku-5.5`, is blocked by the course key's guardrail. |
| 2026-10-13 | **EDI@Energy licence** (D0): PDFs used locally for the course only, not in git, cited in every answer | bdew-mako.de forbids reuse in own products without permission. |
| 2026-10-13 | **Agent architecture A:** one `create_agent` with `search_kb` + 3 domain tools | Least code; fits the 5-day budget. |
| 2026-10-13 | **Language:** answers in the question's language (DE or EN), English UI, German KB | Real users work in German; reviewers read English. |
| 2026-10-13 | **Domain and user:** the MaKo Copilot for MaKo clerks at MSBs and DSOs; public sources only | Founder's domain knowledge; professional users; lower liability. |
| 2026-10-13 | **Streamlit**, **OpenRouter** via `langchain-openai`, **Chroma** | User choice; course requirement; simple local store with metadata filters. |

## 7. Experiments

The RAG system is evaluated with RAGAs on 15 golden questions (11 German, 4 English), with `anthropic/claude-sonnet-5.5` as the judge. Method, per-question results and limitations: [evaluation.md](evaluation.md).

| Run | Faithfulness | Answer relevancy | Context precision | Context recall |
|---|---|---|---|---|
| Baseline | 0.90 | 0.93 | 0.68 | 0.97 |
| After the prompt rules (#47) | 0.98 | 0.93 | 0.71 | 0.97 |
| After row-level chunks (#48) | 1.00 | 0.94 | 0.65 | 1.00 |
| After reranking (#49) | 0.90 | 0.94 | 0.81 | 0.93 |
| After the split-word fix (#50) | 0.92 | 0.94 | 0.83 | 0.93 |
| After the candidate-pool fix (#51) | 0.94 | 0.93 | 0.89 | 1.00 |
| After the switch to Qwen embeddings (#52–#54) | 0.93 | 0.86 (0.93 in an uncommitted e5 re-score) | 0.91 | 1.00 |

Headlines:
- **The baseline found a wrong answer:** a retrieval miss on one row of a GPKE process table, after which the model contradicted the source. Three prompt rules removed the contradiction; row-level chunks fixed the miss.
- **Ranking was the next weak spot:** context precision 0.65 → 0.91 through Jev reranking, the per-step cap and the candidate-pool fix, with recall back at 1.00.
- **Answer relevancy changed scale, not quality,** with the Qwen switch: the same answers score 0.93 with e5 embeddings.
- **The judge's spread was measured:** context precision separates runs best; faithfulness and recall sit at 1.00 most of the time, and their low scores fell on real failures where checked; answer relevancy does not separate, so no decision rests on it.

Why the embedding model changed, and what it cost: [embedding-model-decision.md](embedding-model-decision.md).

## 8. Setup and running

```bash
uv sync
cp .env.example .env                 # then set OPENROUTER_API_KEY
uv run python -m src.rag.sources     # downloads the 12 source PDFs into data/raw/
uv run python -m src.rag.ingest      # builds the knowledge base (about an hour)
uv run streamlit run app.py
uv run pytest                        # offline tests
uv run pytest -m live                # real OpenRouter calls (about $0.05)
```

The PDFs are not in git because of their licences. The suite has 391 offline and 53 live tests; results are in [testing-results.md](testing-results.md). More detail: [README › Quick start](../README.md#quick-start).

## 9. Known limitations and risks

- **Licence:** the EDI@Energy documents carry no licence, and reuse in own products needs written permission from BDEW / Energie Codes und Services GmbH. For the course they stay local, out of git, and cited. PyMuPDF is AGPL; revisit before any commercial use.
- **Answers are operational help, not legal advice.** The model can still be wrong; the cited PDF is binding.
- **Speed:** an answer takes about 10–45 s (smoke run 2026-10-16: 12 s for an ID check, 22–25 s for a knowledge-base question, 46 s for a pasted APERAK with two searches; refusals about 7 s). Each search makes embedding calls to OpenRouter.
- **Network dependency:** if the embedding call fails, the search falls back to BM25 only and says so in the RAG steps.
- **Jev thresholds are specific to `typesafe/jev-1.13`,** and `langchain-typesafe` is an alpha library. A follow-up question once scored 0.51 against the 0.7 off-topic threshold, so the margin can shrink.
- **The guard fails open:** when Jev errors, the pattern rules decide alone (with a visible note). The log then records only that an error happened.
- **Rate limit per browser session:** it resets on reload; over-long messages are rejected before they count. There is no authentication.
- **The KB is German only:** English questions get English answers built from German passages.
- **Evaluation size:** 15 questions, one run per version, one judge. The scores show failure modes, not small differences.
- **Retrieval gaps:** a passage that only BM25 finds can still miss the candidate pool; the split heading "UTILMD- Nachrichtenbeschreibung" and about 15 other split words from heading or line joins remain; one WiM table with merged header cells and picture-text blocks are chunked as plain text.
- **Cost display is a floor:** Jev output is priced at 0. An answered question costs about $0.001 with the default model.
- **The ingest is heavy:** about an hour and about 950 MB of RAM, mostly PDF extraction and chunking; it prints its summary only at the end.
- **Regulation changes:** new EDI@Energy formats arrive every April and October; each needs a re-check of the deadline rules and a re-ingest.
- Open review findings are listed in [dev-plan.md › Deferred review findings](../dev-plan.md#deferred-review-findings); the full discussion is in [reflection.md](reflection.md).

## 10. Future improvements

Ranked by value for a real clerk ([reflection.md](reflection.md)):
1. A larger evaluation set with real clerk questions, including "not covered" ones, run on every KB or prompt change, with repeated runs to measure variance.
2. AHB rule checks per Prüfidentifikator in `explain_edifact`, so the tool says *which* field is missing (D5 option b).
3. Automated KB updates when a new format release is published, with a diff of changed rules.
4. More processes: gas (GeLi Gas, WiM Gas) and EEG deadline variants.
5. User accounts and server-side limits, then a pilot with 3–5 metering point operators once the licence question is solved.
6. Threshold calibration as a scheduled job, not a one-off.

Also out of course scope ([dev-plan.md › Later](../dev-plan.md#later-out-of-course-scope)): one embedding call per search instead of one per query; a hosted reranker (not available to the course key); a tools playground and a help/glossary tab; a §30 MsbG price-cap calculator; an API for message validation in pipelines.
