# MaKo Copilot

A chatbot for clerks (*MaKo-Sachbearbeiter*) at German metering point operators and network operators. It answers questions about electricity market communication from the official rules, with citations. It also has three deterministic tools:
- a check-digit validator for market IDs;
- a deadline calculator on the MaKo working-day calendar;
- an explainer for pasted EDIFACT messages (UTILMD, MSCONS, APERAK).

Built for Turing College Sprint 2 (RAG + tool calling) with LangChain, OpenRouter and Streamlit.

![A German question answered with citations; the RAG steps show the rewritten queries, filters, hit counts and Jev grades](docs/screenshots/01-rag-answer.png)

**Deadline tool card:** `calc_deadline` returns the latest transmission date, the skipped weekends and holidays, and the cited source.

![The answer to an MSB-change deadline question; the Tool calls card shows search_kb and calc_deadline with its arguments, the skipped days and the BNetzA source](docs/screenshots/02-tool-card.png)

**Pasted APERAK explained:** `explain_edifact` parses the message and extracts the error code Z29 and its free text; the agent looks up the rule in the knowledge base.

![A pasted APERAK rejection explained in German; the Tool calls card shows explain_edifact's parse with message type, version, error code Z29, its text and references](docs/screenshots/03-aperak-paste.png)

**Refusals and session cost:** an injection attempt and an off-topic question are refused; each answer shows its tokens and cost, and the sidebar adds up the session.

![An invalid MaLo-ID answered with tokens and cost, an injection attempt refused, an off-topic question refused; the sidebar shows session tokens and session cost](docs/screenshots/04-refusal-and-usage.png)

## Quick start

You need Python 3.12, [uv](https://docs.astral.sh/uv/) and your own [OpenRouter](https://openrouter.ai/) API key.

```bash
uv sync
cp .env.example .env          # then set OPENROUTER_API_KEY in .env
uv run python -m src.rag.sources   # downloads the 12 source PDFs into data/raw/
uv run python -m src.rag.ingest    # builds the knowledge base in data/vectorstore/
uv run streamlit run app.py
```

- **The PDFs are not in git** because of their licences (see [Sources and licences](#sources-and-licences)). The sources command fetches them from the publishers' URLs listed in [`data/raw/manifest.yaml`](data/raw/manifest.yaml).
- **The ingest step** turns the PDFs into 6,294 chunks, embeds them with `qwen/qwen3-embedding-8b` via OpenRouter (only through the zero-data-retention providers Nebius and DeepInfra), and writes a Chroma store plus a BM25 corpus. Re-running it skips unchanged documents.
- **How long it takes** (measured on a fresh clone, Windows laptop, CPU only):
  - `uv sync`: 25 s;
  - the PDF download: 82 s (40 MB);
  - the ingest: about an hour (58 min on the fresh clone, 64 min for the rebuild with chunker v4, about 57 min with chunker v6; v7 about an hour, not timed; 67 min with Qwen via OpenRouter), most of it PDF extraction and chunking of the large EDI@Energy guides: switching from local e5 to API embeddings did not shorten it.

  The ingest still downloads e5's tokenizer files (a few MB; the chunker counts tokens with them); the e5 model itself (about 1.1 GB) is only downloaded when `EMBEDDING_MODEL` is set back to it. The ingest prints its summary only at the end.
- **`OPENROUTER_API_KEY` is the only secret.** `.env` is gitignored. After editing `.env`, restart the app; settings and clients are cached.
- If you skip a step, the app tells you what is missing: a missing key, an empty knowledge base.

Try the example buttons under the welcome message (later under **Try an example** in the sidebar), or follow the [demo walkthrough](docs/demo-walkthrough.md). To see exactly what the model was sent (system prompt, history, retrieved passages) and what it returned, turn on **Show prompt inspector** in the sidebar.

## Models

All model calls go through OpenRouter, as the course requires. The decision model is included: its `base_url` is `https://openrouter.ai/api`.

The settings below are **roles**, not different models: the answer model (the main model, the agent) and the helper model (query rewriting) both default to `openai/gpt-6-luna`, but each can be changed on its own.

| Setting (`.env`) | Default | Used for |
|---|---|---|
| `ANSWER_MODEL` | `openai/gpt-6-luna` | the agent: tool choice and the answer |
| `ANSWER_FALLBACK_MODEL` | `anthropic/claude-haiku-4.5` | tried automatically when the answer model is blocked or withdrawn (OpenRouter 403/404, or 400 for an unknown model) before anything was streamed; the answer names the switch. Another provider family; ≈ $0.009 per question vs ≈ $0.0005 for the default |
| `HELPER_MODEL` | `openai/gpt-6-luna` | query rewriting (multi-query) |
| `DECISION_MODEL` | `typesafe/jev-1.13` | input guard (injection + topic) and relevance grading of passages |
| `EMBEDDING_MODEL` | `qwen/qwen3-embedding-8b` | embeddings via OpenRouter, pinned to zero-retention providers; `intfloat/multilingual-e5-base` embeds locally instead (sentence-transformers, no API call); set `RETRIEVAL_MIN_SCORE=0.75` with it, no re-ingest needed ([switching the embedding model](docs/default-settings.md#switching-the-embedding-model)) |
| `LOG_DIR` | `logs` | JSON turn logs |

Which models one question calls, with all switches on:

| Step | Model (role) | Calls |
|---|---|---|
| Input guard | `typesafe/jev-1.13` (decision) | 1 per question |
| Agent: tool choice and the answer | `openai/gpt-6-luna` (answer) | 1 per agent step, usually 2–4 |
| Inside each `search_kb`: query rewriting | `openai/gpt-6-luna` (helper) | 1 per search (switch **Query rewriting**) |
| Inside each `search_kb`: embeddings | `qwen/qwen3-embedding-8b` (embedding) | 1 per query, up to 4 per search |
| Inside each `search_kb`: relevance grading | `typesafe/jev-1.13` (decision) | 1 per search (switch **Relevance grading**) |

Outside the app, the RAGAs evaluation (`eval/score.py`) uses `anthropic/claude-sonnet-5.5` as its judge, another model family than the answer model ([docs/evaluation.md](docs/evaluation.md)).

**Switching the answer model:** the sidebar's **Answer model** box switches between `openai/gpt-6-luna`, `anthropic/claude-haiku-4.5` and `anthropic/claude-sonnet-5.5` at runtime; the conversation continues with the new model. Measured cost of one ID-check question: $0.0005 / $0.0088 / $0.0226. The helper model and Jev stay fixed, because their prompts and thresholds were tuned for them.

If your key cannot use a model (guardrail, unknown id or no endpoint), the app says the model "is not available for your OpenRouter key" or "OpenRouter refused this model". For the answer model, the app first retries once with `ANSWER_FALLBACK_MODEL` and says so above the answer; you see the error only if the fallback fails too, and then you can pick another answer model in the sidebar. For the helper or decision model, set `HELPER_MODEL`/`DECISION_MODEL` in `.env` and restart.

The Jev thresholds in `src/config.py` were calibrated for `typesafe/jev-1.13`. Re-calibrate them if you change the decision model (`uv run pytest -m live tests/live/test_guard_live.py -s` prints the table).

**Cost:** `openai/gpt-6-luna` costs $0.10 / $0.50 per million input / output tokens; Jev about $0.04 per million input tokens. An answered question costs about $0.001. The sidebar shows tokens and cost per answer and per session.

## How it works

```mermaid
flowchart TD
    U[User message] --> V["Input checks<br/>length, control characters, rate limit"]
    V --> G["Input guard<br/>DE/EN heuristics + Jev: injection and topic"]
    G -- refused --> R[Friendly refusal]
    G -- ok --> A["Agent (LangChain create_agent)<br/>answer model via OpenRouter"]
    A --> S[search_kb]
    A --> T1[validate_id]
    A --> T2[calc_deadline]
    A --> T3[explain_edifact]
    S --> Q["Multi-query rewriting"] --> F["Metadata filters<br/>filled by the agent"] --> H["Hybrid: BM25 + vector<br/>fused with RRF"] --> J["Jev grading and reranking<br/>max. 2 pieces per process step"]
    J --> KB[("Chroma + BM25<br/>12 documents, 6,294 chunks")]
    A --> UI["Answer with [n] citations<br/>Tool calls · RAG steps · Fundstellen · usage"]
```

**RAG (`src/rag/`).**
- **Ingest:** PDFs become Markdown (`pymupdf4llm`), are split at headings into chunks of at most 400 e5 tokens, get a "title › heading path" prefix, and carry document metadata (type, message type, format version). Process tables (GPKE, WiM, MaBiS) are reassembled row by row across page breaks: each process step is its own chunk, headed by "Nr. · Aktion · Frist". Words that the PDF split at a table-cell line break are joined again.
- **`search_kb`:**
  1. The helper model rewrites the question into three German search queries for the German KB, so English questions work too and abbreviations are expanded. Together with the original, that makes up to four queries: query translation.
  2. The agent fills `message_type`/`doc_type` filters (structured retrieval), with a retry without filters on zero hits.
  3. BM25 and vector hits are fused with reciprocal rank fusion (hybrid search).
  4. Jev grades the top 15 fused candidates, plus each list's top three hits, against the question, drops unrelated ones and keeps the best six, sorted by grade, with at most two pieces of one process step. Without Jev, the fusion order is kept.

  Cosine scores alone could not separate relevant from off-topic passages (measured with e5). If the embedding call fails, the search continues with BM25 only and says so in the RAG steps. The passages reach the model inside `<quelle>` delimiters as untrusted data, numbered for `[n]` citations.

**Tools (`src/tools/`).** All tools are deterministic, need no network, and never raise. On bad input they return an error the agent can read.
- `validate_id`: the BDEW check digit for MaLo-IDs (not Luhn) and the other 11-character IDs; length and charset for MeLo-IDs.
- `calc_deadline`: 23 GPKE/WiM rules verified against the BNetzA PDFs, on the MaKo Werktag calendar (no weekends, 24.12/31.12, or holidays of any state). Unsupported cases are refused, never guessed.
- `explain_edifact`: tokenizer, segment labels, structure checks (segment count, references, date formats, IDs) and APERAK error-code extraction. The agent then looks the code up with `search_kb`.

**Security (`src/security/`).**
- **Input validation:** at most 4,000 characters, or 20,000 for an EDIFACT paste; invisible characters stripped; 20 messages per 5 minutes per session.
- **Input guard:** DE/EN pattern rules plus one Jev request that asks two things:
  - is this an injection attempt (refused at ≥ 0.5)?
  - is it on topic (off-topic refused at ≥ 0.7; greetings are allowed)?

  Refused or failed turns never reach the agent's history. If Jev is down, the pattern rules decide alone, and the UI says so.
- **Errors:** provider failures are shown as friendly messages (`src/errors.py`).
- **Logs:** `logs/turns.jsonl` holds metadata only, never message text or keys.

## Documentation

| Document | What it covers |
|---|---|
| [Project documentation](docs/project-documentation.md) | overview, goals, users, features, requirements tracker, decisions log, known limitations |
| [Requirements map](docs/requirements-map.md) | where each requirement is implemented, documented and proven (code, docs, live evidence, tests, demo) |
| [Technical documentation](docs/technical-documentation.md) | architecture, files and functions, configuration, security, dependencies, changelog |
| [Code walkthrough](docs/code-walkthrough.md) | a guided tour from `app.py`; every click followed through the code |
| [Core concepts](docs/core-concepts.md) | study guide: RAG, embeddings, hybrid search, reranking, tool calling, security, evaluation, glossary |
| [Default settings](docs/default-settings.md) | every default value and why, checked against the code by script |
| [Testing results](docs/testing-results.md) | test strategy, inventory, measured coverage, live checks, gaps |
| [Evaluation](docs/evaluation.md) | the RAGAs runs, what moved and why, whether the judge discriminates |
| [Embedding-model decision](docs/embedding-model-decision.md) | local e5 vs Qwen via OpenRouter, the problems, how decisions are made |
| [Reflection](docs/reflection.md) | failure modes, edge cases, improvements |
| [Tool calling](docs/tools-calling.md) | the four tools: arguments, checks, outputs, limits, and example prompts with their results |
| [How to handle future updates](docs/how-to-handle-future-updates.md) | new EDI@Energy releases (format-release selection design), changed rules, calendar, models, embeddings, libraries |
| [What's inside the vector store](docs/whats-inside-the-vectorstore.md) | every file under `data/vectorstore/`: the two Chroma collections, its tables and index files, `chunks.jsonl`, `index_state.json` |
| [Embedding benchmarks](docs/embedding-benchmarks.md) | the knowledge base in numbers (documents, pages, chunks, sizes), RAGAs scores, Qwen vs e5 |
| [Supported queries](docs/supported-queries.md) | every query type, one row per variation (message type, ID kind, process), two example prompts each |
| [Demo walkthrough](docs/demo-walkthrough.md) and [presentation guide](docs/presentation-guide.md) | the demo script with timings; talking points and likely questions |
| [Demo prep](docs/demo-prep.md) | review Q&A: where the vector database lives, how the LLM reaches it, which calls go through OpenRouter |
| [dev-plan.md](dev-plan.md) | plan, progress, decisions, risks, deferred review findings |

## Requirement map

[docs/requirements-map.md](docs/requirements-map.md) lists every core and optional requirement from the task description with its status (done, partial, not done), the code that implements it and where to see it, plus the features built beyond the brief. In short: all core requirements are done; optional tasks: 4 of 4 easy, 4 of 10 medium done and 3 partial, 3 of 7 hard (hybrid search, multi-language, RAG evaluation).

**Where to see sources and tool calls:** every answer has three expanders:
- **Tool calls**: tool, input, result, duration;
- **RAG steps**: queries, filters, hits per method, Jev grades, the per-step cap and the fusion rank of every kept passage;
- **Fundstellen**: `[n]` → document, section, page, score, text.

The sidebar shows the session's tokens and cost.

## Evaluation

The RAG system is evaluated with RAGAs on 15 golden questions (11 German, 4 English), with `anthropic/claude-sonnet-5.5` as the judge. Method, per-question results and limitations: [docs/evaluation.md](docs/evaluation.md). Whether the judge actually separates good from bad answers, with the measured spread: [Does the judge discriminate?](docs/evaluation.md#does-the-judge-discriminate).

| Run | Faithfulness | Answer relevancy | Context precision | Context recall |
|---|---|---|---|---|
| Baseline | 0.90 | 0.93 | 0.68 | 0.97 |
| After the prompt rules it led to | 0.98 | 0.93 | **0.71** | 0.97 |
| After row-level chunks for process tables | **1.00** | **0.94** | 0.65 | **1.00** |
| After reranking and the split-word fix | 0.92 | **0.94** | 0.83 | 0.93 |
| After the candidate-pool fix | **0.94** | 0.93 | 0.89 | **1.00** |
| After the switch to Qwen embeddings | 0.93 | 0.86 (0.93 in an uncommitted e5 re-score) | **0.91** | **1.00** |

- **Retrieval finds the facts:** recall 1.00 after row-level chunks (0.97 before); 0.93 after reranking because of one English question, and 1.00 again after the candidate-pool fix (see below).
- **Reranking fixed most of the ranking:** precision 0.65 → 0.81, and 0.83 with the split-word fix. With one chunk per process step, neighbouring steps of the same table used to rank above the one the question names; Jev now orders them, and in the last run ten of eleven German questions score 1.00.
- **The baseline found one wrong answer:** a retrieval miss on a single row of a process table, after which the model contradicted the source. It also found smaller slips: added "unverzüglich", a wrong abbreviation, an English question answered in German.
- **Three prompt rules fixed most of it:** fully supported answers rose from 11 to 14 of 15.
- **Row-level chunks fixed the retrieval miss:** the step was split over three pages; now it is one chunk with its deadline, and all 15 answers are fully supported. Ranking was the next weak spot.
- **Reranking cost one answer:** for the device-takeover question, the passage with the rule is ranked 30th–35th by vector search and falls out of the candidates when the rewriter adds broad queries. Jev then promoted a neighbouring step's rule ("4th working day *before*" instead of "*after*"). The split-word fix ("Geräteübernahme- angebot" → "Geräteübernahmeangebot") made the passage findable by BM25 but did not bring recall back.
- **The candidate-pool fix won it back:** each list's top three hits now always reach Jev, so a passage only BM25 finds can't be outvoted. Recall 1.00, precision 0.89, and the device-takeover answer is right again.
- **Qwen embeddings held the quality:** after moving from local e5 to `qwen/qwen3-embedding-8b` via OpenRouter, recall stays 1.00, precision is 0.91 and faithfulness 0.93. Answer relevancy reads 0.86 because the metric now uses Qwen's embeddings; a re-score of the same answers with e5 embeddings (not committed; judgements cached, so it cost nothing) gave 0.93. Answers are slower: collecting the 15 answers took 453 s instead of 168 s (about 30 s instead of 11 s per question, `collect_seconds` in the result files). [docs/evaluation.md](docs/evaluation.md) has the details.

```bash
uv run python -m eval.collect                                         # answers from the real agent (~$0.02)
uv run --project eval python -m eval.score --run eval/runs/<run-id>    # RAGAs in an isolated env (cold run ~$2)
uv run --project eval python -m eval.score --run eval/runs/<run-id> --limit 2   # smoke test: first 2 questions only, writes <run-id>-first2.*
```

Two helpers, run from the app environment:

```bash
# Does the judge discriminate? Spread of every metric over all committed results (no model calls, free)
uv run python -m eval.judge_spread

# Which passages does a question retrieve? Search only: no agent, no answer model; writes nothing
uv run python -m eval.check_retrieval                                  # the three questions that once missed their passage
uv run python -m eval.check_retrieval "Bis wann muss der Netzbetreiber im WiM-Prozess auf die Anmeldung antworten?"
uv run python -m eval.check_retrieval "What is the Werktag?" "Wo sind die APERAK-Fehlercodes definiert?"   # several at once
```

`check_retrieval` calls the helper model, the embeddings and Jev (fractions of a cent per question) and searches with the filter `doc_type = festlegung`. For each question it prints the queries, the graded candidate pool in RRF order, and the final passages with chunk id, page, RRF rank and grade.

## Tests

```bash
uv run pytest            # offline: fake models, a fixture knowledge base, AppTest UI tests
uv run pytest -m live    # real OpenRouter calls (about $0.05), needs the built knowledge base
```

The suite has 391 offline and 53 live tests. On the final check (a fresh clone of the submission repo, 2026-10-14, before the Phase 6 stretch features), all 277 offline and 51 live tests passed. The live suites check:
- the agent picks the right tool and cites the expected source (`tests/live/test_agent_live.py`, `test_tools_live.py`);
- the guard refuses every prompt in the adversarial list and passes the normal, follow-up and greeting lists (`test_guard_live.py`, lists in `tests/security_prompts.py`);
- the helper and Jev behave as calibrated (`test_rag_models.py`).

## Project layout

```
app.py                 Streamlit UI only
src/config.py          settings from .env
src/llm.py             OpenRouter clients (chat models and Jev)
src/agent.py           agent, system prompt, tool registry, streaming
src/examples.py        example prompts (welcome grid, sidebar)
src/errors.py          friendly error texts
src/observability.py   token usage, cost, JSON turn logs
src/rag/               sources, ingest, chunking, store, BM25, retriever, grading, search_kb
src/tools/             validate_id, calc_deadline (+ Werktag calendar), explain_edifact
src/security/          input validation, injection and topic guard
data/raw/              manifest.yaml and SOURCES.md (PDFs are downloaded, not tracked)
data/demo/             our own demo EDIFACT messages (fictitious IDs)
docs/                  demo walkthrough, reflection, spec, plans, research
tests/                 offline tests; tests/live/ for real model calls
```

## Sources and licences

The knowledge base uses public documents only; [`data/raw/SOURCES.md`](data/raw/SOURCES.md) lists URL, version and licence per file.
- **BNetzA determinations** (GPKE, WiM, MaBiS, BK6-24-174): CC BY-ND 4.0 DE as claimed by BNetzA; cited and reproduced unaltered.
- **MsbG:** a German statute, public domain (§ 5(1) UrhG).
- **EDI@Energy documents** (UTILMD, MSCONS, APERAK AHB/MIG, Prüfidentifikatoren): © BDEW / Energie Codes und Services GmbH. No licence is granted, and bdew-mako.de forbids reuse in own products without permission. This project uses them **locally for the course only**: they are not in git, and every answer cites them. Written permission is needed before any commercial use.
- **EDIFACT test fixtures** in `tests/fixtures/edifact/` come from [hupe1980/mako](https://github.com/hupe1980/mako) (MIT; see [its licence file](tests/fixtures/edifact/LICENSE-MIT)). The demo messages in `data/demo/` are our own, with fictitious IDs.
- **PyMuPDF / pymupdf4llm** are AGPL: fine for this course project; revisit before any commercial use.

## Known limitations

See [docs/reflection.md](docs/reflection.md) for the full discussion. In short:
- Jev thresholds are specific to `typesafe/jev-1.13`, and `langchain-typesafe` is an alpha library.
- The rate limit is per browser session and resets on reload (the sidebar's **New conversation** button keeps it). Over-long messages are rejected before they count.
- PDF extraction is not perfect: one WiM table with merged header cells and picture-text blocks are chunked as plain text, and a heading such as "UTILMD- Nachrichtenbeschreibung" keeps a split word (HTML tags and words split at a table-cell line break are cleaned up since chunker v4 and v7).
- The KB is German only: English questions get English answers built from German sources.
- Answer quality is measured on 15 questions only, by one LLM judge (see [docs/evaluation.md](docs/evaluation.md) › Limitations).
- Speed: with embeddings via OpenRouter, an answer takes about 10–45 s (smoke run 2026-10-16: 12 s for an ID check, 22–25 s for a knowledge-base question, 46 s for a pasted APERAK with two searches); refusals take about 7 s.
- Memory: with Qwen via OpenRouter, the app and the evaluation no longer load a local embedding model. The ingest is still heavy (about 950 MB and an hour, mostly PDF extraction), so run it on its own. Embedding needs the network: if OpenRouter is down, searches fall back to BM25 only. Why the switch was made and what it cost: [docs/embedding-model-decision.md](docs/embedding-model-decision.md).
- Open review findings are tracked in [dev-plan.md](dev-plan.md#deferred-review-findings).
