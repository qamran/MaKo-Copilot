# Requirements map

Every requirement from [task-description.md](../task-description.md), with its status and where it is implemented. Status as of 2026-10-19.
- **Done:** implemented, tested, and visible in the app or the docs.
- **Partial:** part of the task is done; the gap is named.
- **Not done:** out of scope for this project.

**Count:** all core requirements done. Optional tasks: 4 of 4 easy; 4 of 10 medium done and 3 partial; 3 of 7 hard. The bonus rule ("at least 2 medium and 1 hard") is met.

## Core requirements

### 1. RAG implementation

| Requirement | Status | Where in the code | Where to see it |
|---|---|---|---|
| Knowledge base for the domain | Done | `data/raw/manifest.yaml` (12 public MaKo sources), `src/rag/sources.py` (download), `src/rag/ingest.py` (build) | [README › Quick start](../README.md#quick-start), `data/raw/SOURCES.md` |
| Document retrieval with embeddings | Done | `src/rag/embeddings.py` (`OpenRouterEmbeddings`: `qwen/qwen3-embedding-8b`, pinned to zero-data-retention providers; local `E5Embeddings` as fallback), `src/rag/store.py` (Chroma, one collection per model) | [embedding-model decision](embedding-model-decision.md) |
| Chunking strategy | Done | `src/rag/pdf.py` (PDF → Markdown, HTML and split-word cleanup), `src/rag/chunking.py` (heading-based split, 400-token cap, one chunk per process-table step) | [reflection › 2](reflection.md) |
| Similarity search | Done | `src/rag/retriever.py` `vector_hits`, `search` | RAG steps expander |

### 2. Tool calling (at least 3 tools)

| Tool | Status | Where in the code | What it does |
|---|---|---|---|
| `validate_id` | Done | `src/tools/ids.py` | MaLo-ID check digit (BDEW, not Luhn), other 11-character IDs, MeLo-ID format |
| `calc_deadline` | Done | `src/tools/deadlines.py`, `src/tools/mako_calendar.py` | GPKE and WiM deadlines in working days (all 16 Bundesländer's holidays, 24.12 and 31.12) |
| `explain_edifact` | Done | `src/tools/edifact.py` | tokenizes a pasted EDIFACT message, checks its structure, extracts APERAK error codes |
| `search_kb` (retrieval as a tool) | Done | `src/rag/search_tool.py` | the agent's knowledge-base search with filter arguments |

Each tool is a LangChain `@tool` with a Pydantic args schema and returns an error the agent can read instead of raising. The agent is `src/agent.py` `build_agent`.

### 3. Domain specialisation

| Requirement | Status | Where in the code | Where to see it |
|---|---|---|---|
| Specific domain | Done | German energy-market communication (MaKo) for clerks at metering-point operators and grid operators | [selected-domain](ideation/selected-domain.md), [CONTEXT.md](../CONTEXT.md) (glossary) |
| Focused knowledge base | Done | BNetzA determinations (GPKE, WiM, MaBiS), EDI@Energy guides (UTILMD, MSCONS, APERAK), MsbG | `data/raw/SOURCES.md` |
| Domain-specific prompts and responses | Done | `src/agent.py` `AGENT_PROMPT` (cite every claim, deadline wording as in the source, answer language, "not legal advice") | every answer |
| Security measures for the domain | Done | `src/security/injection.py` (input guard: injection + off-topic), `src/security/validation.py` (limits, pastes delimited as data), retrieved text delimited as untrusted data (`src/rag/answer.py`), disclaimer, licensed text never in git (D0) | refusals in the demo, [reflection › 3](reflection.md) |

### 4. Technical implementation

| Requirement | Status | Where in the code |
|---|---|---|
| LangChain with OpenRouter | Done | `src/llm.py` (`ChatOpenAI(base_url="https://openrouter.ai/api/v1")`, Jev via `langchain-typesafe`), `src/agent.py` (`create_agent`) |
| Error handling | Done | `src/errors.py` (`friendly_error`: a specific message per failure type), `app.py` (no tracebacks in the UI), fallbacks on every model call (see [Beyond the brief](#beyond-the-brief)) |
| User input validation | Done | `src/security/validation.py` `check_input` (empty, 4,000 / 20,000 characters for EDIFACT, control characters), `RateLimiter` |

### 5. User interface (Streamlit)

| Requirement | Status | Where in the code | Where to see it |
|---|---|---|---|
| Intuitive interface | Done | `app.py` (chat, sidebar with toggles and example prompts) | `docs/screenshots/` |
| Show context and sources | Done | `app.py` `render_sources` | Fundstellen expander: `[n]` → document, section, page, score, grade, text |
| Display tool-call results | Done | `app.py` `render_tool_cards` | Tool calls expander: tool, input, result, duration |
| Progress indicators | Done | `app.py` (`st.status`: "Checking input…", "Running search_kb…", "Done · n tool calls") | while a turn runs |

## Optional tasks

### Easy

| Task | Status | Where in the code |
|---|---|---|
| Conversation history and export | Done | `st.session_state.messages`; earlier turns go to the agent through `app.py` `history_for_agent`; export through `src/export.py` |
| Visualisation of the RAG process | Done | `app.py` `render_rag_steps`: rewritten queries, filters, hits per method, Jev grades, per-step cap, fusion ranks |
| Source citations in responses | Done | `[n]` in every answer, mapped to Fundstellen (`src/rag/search_tool.py` `citation_offset`) |
| Interactive help or chatbot guide | Done | sidebar "Try an example" (`src/examples.py`), [demo walkthrough](demo-walkthrough.md) |

### Medium

| Task | Status | Where in the code |
|---|---|---|
| Multi-model support | Done | sidebar answer-model switch (`src/config.py` `ANSWER_MODELS`, `src/llm.py`); automatic fallback model (`src/agent.py` `stream_with_fallback`, `ANSWER_FALLBACK_MODEL`) |
| Prompt-injection protection | Done | `src/security/injection.py`: DE/EN heuristics + the Jev classifier (`make_guard`), thresholds calibrated on `tests/security_prompts.py` |
| Token usage and costs | Done | `src/observability.py` (`TurnUsage`, `UsageCallback`, `price_for`); sidebar Usage and a caption under each answer |
| Logging and monitoring | Done | `src/observability.py` `log_turn` → `logs/turns.jsonl` (metadata only, never message text or secrets) |
| Export in various formats | Partial | `src/export.py`: JSON and Markdown. **Missing:** PDF, CSV |
| Rate limiting and API key management | Partial | `src/security/validation.py` `RateLimiter` (per browser session). **Missing:** per-user limits; key management beyond `.env` |
| Visualisation of tool-call results | Partial | tool cards show structured results (deadline rule with skipped days, EDIFACT segments and findings). **Missing:** charts or other visual elements |
| Real-time data updates to the KB | Not done | — |
| User authentication and personalisation | Not done | — |
| Tools from a remote MCP server | Not done | — |

### Hard

| Task | Status | Where in the code |
|---|---|---|
| Hybrid search | Done | `src/rag/bm25.py` (BM25) + `src/rag/retriever.py` `rrf`, `_fused` (vector + BM25, reciprocal rank fusion) |
| Multi-language support | Done | answers in the question's language (German or English) over a German knowledge base; the query rewriter translates English questions (`src/rag/query_translation.py`) |
| Evaluation of the RAG system | Done | `eval/` (RAGAs: `collect.py`, `score.py`, `judge_spread.py`), [evaluation](evaluation.md): 7 runs, 15 golden questions, the judge's discrimination measured |
| A/B testing of RAG strategies | Not done | (the sidebar toggles and the 7 RAGAs runs compare strategies, but not as an A/B test with users) |
| Automated KB updates | Not done | — (re-running the ingest only re-indexes changed files) |
| Advanced analytics dashboard | Not done | — |
| Tools as MCP servers | Not done | — |

## Beyond the brief

Features that no requirement asked for, built because a measurement or a review showed the need:

| Feature | Why | Where in the code |
|---|---|---|
| Query rewriting into several queries | finds passages that a single query misses | `src/rag/query_translation.py` |
| Metadata filters filled by the agent | narrows the search to one message type or document type | `src/rag/search_tool.py` `SearchKbArgs`, `src/rag/retriever.py` `Filters` |
| Relevance grading with an anchored rubric (Jev) | e5 cosine scores could not separate relevant from off-topic passages | `src/rag/grading.py` |
| Reranking: Jev orders a wider pool; at most 2 pieces per process step; each list's top 3 always graded | context precision 0.65 → 0.91 with recall 1.00 | `src/rag/retriever.py` `search`, `_candidates`, `_cap_per_step` |
| Process-table rows as chunks | a GPKE rule sat in a chunk without its step and deadline | `src/rag/chunking.py` (chunker v6) |
| Fallback on every model call | the app keeps working when a model fails: rewriter → original query, Jev → heuristics or fusion order, embeddings → BM25, answer model → fallback model | `src/rag/retriever.py`, `src/security/injection.py`, `src/agent.py` `stream_with_fallback` |
| Zero-data-retention pinning for embeddings | licence decision D0: licensed text only to ZDR providers; any other provider is refused | `src/rag/embeddings.py` `PROVIDER_ROUTING`, `ALLOWED_PROVIDERS` |
| Offline tests can't reach a model provider | a forgotten mock fails the test instead of billing a request | `tests/conftest.py` `no_model_network` |
| Live test suite | real models, real knowledge base, adversarial prompts | `tests/live/` (`uv run pytest -m live`) |

## Evaluation criteria

How the course's evaluation criteria map to documents:

| Criterion | Read |
|---|---|
| RAG principles, the tool-calling implementation | [README › How it works](../README.md#how-it-works), [design spec](superpowers/specs/2026-10-13-mako-copilot-design.md) |
| Code organisation | [README › Project layout](../README.md#project-layout) |
| Error scenarios and edge cases | [reflection › 7](reflection.md) (edge cases pinned by tests), `src/errors.py` |
| A relevant knowledge base | `data/raw/SOURCES.md`, [README › Sources and licences](../README.md#sources-and-licences) |
| Security considerations | [reflection › 3](reflection.md), `src/security/` |
| Problems with the application, improvements | [reflection](reflection.md), [evaluation › What we would change next](evaluation.md#what-we-would-change-next), [dev-plan › Deferred review findings](../dev-plan.md#deferred-review-findings) |
