# Development Plan

Specialised RAG + tool-calling chatbot built with **Streamlit**, **LangChain** and **OpenRouter**.
Requirements live in [task-description.md](task-description.md).

> **Status:** Phase 0 in progress. Domain **E1, the MaKo Copilot** (German metering and market-communication assistant) was selected for brainstorming on 2026-10-13; details in [docs/ideation/selected-domain.md](docs/ideation/selected-domain.md).
> Every item marked `[DOMAIN]` gets filled in once Phase 0 is done.

## Next steps

1. Resume `superpowers:brainstorming` (architectural path) from **Resume here** in [docs/ideation/selected-domain.md](docs/ideation/selected-domain.md): answer the primary-first-user question, then work through the remaining open questions one at a time.
2. Verify facts and source licences (EDI@Energy/BDEW docs, MsbG, BNetzA) with `mattpocock-skills:research`; stress-test with `mattpocock-skills:grilling`.
3. Fill in **Decisions** (target user, KB sources, tools), write the spec to `docs/superpowers/specs/`, get it approved, then run `superpowers:writing-plans`.

---

## Phase 0: Choose a domain (ideation)

**Goal:** pick a domain that satisfies the course requirements *and* has a plausible path to revenue.

Evaluate each candidate idea against:

| Criterion | Question |
|---|---|
| Paying user | Who pays, and what painful problem does this solve for them? |
| Knowledge base | Can we legally source 20–200 quality documents (PDF/HTML/MD)? |
| Tools | Are there ≥3 genuinely useful domain tools (calc, API, data analysis)? |
| Risk | How costly is a wrong answer (legal/medical/financial liability)? |
| Freshness | Does the data change often? (A need for fresh data favours the "real-time KB updates" optional task.) |
| Demo-ability | Can it be shown convincingly in a 5-minute review? |

**How:** generate and shape ideas with `superpowers:brainstorming`, check the market and the sources with `mattpocock-skills:research`, then stress-test the winner with `mattpocock-skills:grilling`.

**Done when:** domain, target user, KB sources, and the 3+ tools are written into the [Decisions](#decisions) section below.

**Progress:**
- [x] Generate and score candidate domains: [docs/ideation/domain-options.md](docs/ideation/domain-options.md)
- [x] Select a domain to brainstorm: E1, the MaKo Copilot ([docs/ideation/selected-domain.md](docs/ideation/selected-domain.md))
- [ ] Brainstorm E1: target user, language, KB sources, MVP tools (open questions in `selected-domain.md`)
- [ ] Verify facts and source licences (`mattpocock-skills:research`)
- [ ] Stress-test (`mattpocock-skills:grilling`)
- [ ] Record target user, KB sources and tools in Decisions; write and approve the spec

---

## Architecture

```
┌────────────────────────── Streamlit UI (app.py) ──────────────────────────┐
│ chat · sources panel · tool-result cards · st.status progress · sidebar   │
└──────────────────────────────────┬────────────────────────────────────────┘
                                   │
                       ┌───────────▼───────────┐
                       │  Input guard          │  validation, length limits,
                       │  (security/)          │  prompt-injection screening
                       └───────────┬───────────┘
                                   │
                       ┌───────────▼───────────┐
                       │  Agent (LangChain)    │  OpenRouter chat model
                       │  create_agent + tools │  via ChatOpenAI(base_url=…)
                       └──┬─────────────────┬──┘
                          │                 │
             ┌────────────▼───┐     ┌───────▼────────┐
             │ retrieve tool  │     │ domain tools   │  ≥3: calc / API / analysis
             │ (rag/)         │     │ (tools/)       │
             └────────┬───────┘     └────────────────┘
                      │
   query translation (multi-query / HyDE / step-back)
                      │
   structured retrieval (metadata filters via self-query)
                      │
   hybrid search: vector (Chroma) + BM25 → rerank/fuse
                      │
               ┌──────▼──────┐
               │ Vector store│  ← ingest pipeline: load → clean → chunk → embed
               └─────────────┘
```

### Proposed layout

```
sprint2_project/
├── app.py                  # Streamlit entry point (UI only, no business logic)
├── src/
│   ├── config.py           # settings loaded from .env (pydantic-settings)
│   ├── llm.py              # OpenRouter ChatOpenAI / embeddings factory
│   ├── agent.py            # agent construction, system prompt, tool registry
│   ├── rag/
│   │   ├── ingest.py       # load, chunk, embed, persist (CLI: python -m src.rag.ingest)
│   │   ├── retriever.py    # query translation + hybrid + structured retrieval
│   │   └── prompts.py
│   ├── tools/              # one module per tool, each a @tool with a typed schema
│   ├── security/
│   │   ├── validation.py   # input length/charset/rate checks
│   │   └── injection.py    # prompt-injection heuristics + LLM classifier
│   └── observability.py    # logging, token & cost tracking
├── data/
│   ├── raw/                # source documents (gitignored if large/licensed)
│   └── vectorstore/        # persisted Chroma DB (gitignored)
├── eval/                   # RAGAs dataset + runner
├── tests/
├── pyproject.toml
└── .env.example
```

---

## Phase 1: Project setup

- [ ] `uv init` with Python 3.12; add deps: `streamlit`, `langchain`, `langchain-openai`, `langchain-community`, `langchain-chroma`, `rank-bm25`, `pydantic-settings`, `python-dotenv`, `pytest`
- [ ] `src/config.py` reads `OPENROUTER_API_KEY`, model name, and embedding model from `.env`
- [ ] `src/llm.py`: `ChatOpenAI(base_url="https://openrouter.ai/api/v1", api_key=…, model=…)`
- [ ] Smoke test: a minimal Streamlit chat that streams a reply from OpenRouter
- [ ] Add `data/vectorstore/` and `.venv/` to `.gitignore`

**Done when:** `uv run streamlit run app.py` shows a working, streaming chat.

## Phase 2: Knowledge base and basic RAG

- [ ] Collect `[DOMAIN]` documents into `data/raw/`, recording source URL and licence for each
- [ ] Ingest pipeline: loaders → cleaning → `RecursiveCharacterTextSplitter` (start at ~800 tokens with 100 overlap; tune later) → embeddings → Chroma
- [ ] Attach metadata to every chunk: `source`, `title`, `page`, `date`, plus `[DOMAIN]`-specific fields (e.g. category) that structured retrieval can use
- [ ] Embeddings decision: OpenRouter-compatible embedding model vs local `sentence-transformers` (decide and record under Decisions)
- [ ] Basic similarity search with a `k` value and score threshold
- [ ] UI: expandable **Sources** panel showing the chunk text, source and score

**Done when:** a question answered from the KB shows the correct sources in the UI.

## Phase 3: Advanced RAG

- [ ] **Query translation:** multi-query rewriting (plus optionally HyDE or step-back), toggleable in the sidebar
- [ ] **Structured retrieval:** a self-query retriever that turns "docs from 2024 about X" into metadata filters
- [ ] **Hybrid search** *(hard optional)*: BM25 + vector, combined with an `EnsembleRetriever` / reciprocal-rank fusion
- [ ] Domain system prompt: answer only from context, cite sources, and say "I don't know" when context is missing
- [ ] Inline source citations `[1]`, `[2]` mapped to the Sources panel *(easy optional)*

**Done when:** sidebar toggles visibly change the retrieved chunks, and answers carry citations.

## Phase 4: Tool calling

- [ ] Wrap retrieval itself as a tool so the agent decides when to search
- [ ] Implement ≥3 `[DOMAIN]` tools, each with:
  - a Pydantic args schema and validated inputs
  - timeouts and graceful errors that return a message rather than raising
  - unit tests
- [ ] Agent loop with LangChain `create_agent` (or `create_tool_calling_agent`)
- [ ] UI: render each tool call as a card showing tool name, args, result and duration; wrap long steps in `st.status`

**Done when:** each tool can be triggered from chat, and its card shows in the UI.

## Phase 5: Security, validation and error handling

- [ ] Input validation: an empty-input guard, a max length, and control-char stripping
- [ ] **Prompt-injection protection** *(medium optional)*: heuristic patterns, an LLM classifier, and delimiting retrieved content as untrusted data
- [ ] Domain safety: disclaimers and refusal rules for `[DOMAIN]`
- [ ] Error handling: OpenRouter errors, rate limits, timeouts and an empty vector store all surface as friendly `st.error` messages
- [ ] Keep secrets out of logs and the UI; `.env` is never committed

**Done when:** a list of adversarial prompts is handled correctly (tracked in `tests/`).

## Phase 6: Optional upgrades (target: ≥2 medium + ≥1 hard)

| Tier | Task | Notes |
|---|---|---|
| Medium | Prompt-injection protection | Phase 5 |
| Medium | Token usage and cost display | read `usage_metadata` from responses; price table per model; sidebar metrics |
| Medium | Logging and monitoring | structured logging to `logs/`; optional LangSmith tracing |
| Hard | Hybrid search | Phase 3 |
| Hard | RAG evaluation with RAGAs | `eval/`: ~20 Q/A pairs; faithfulness, answer relevancy, context precision/recall |
| Easy | Conversation export (JSON/MD) | `st.download_button` |

Possible stretch goals: multi-model selector (OpenRouter makes this cheap), RAG-strategy A/B testing (reuses the eval harness).

## Phase 7: Polish and reflection

- [ ] README: setup, architecture, screenshots, and known limitations
- [ ] A reflection section covering failure modes, edge cases and future improvements (this is part of the evaluation criteria)
- [ ] Demo script: 5–6 questions that exercise RAG, each tool, a refusal, and an injection attempt

---

## Decisions

| Topic | Decision | Reason |
|---|---|---|
| UI framework | Streamlit | user choice |
| LLM gateway | OpenRouter via `langchain-openai` | course requirement |
| Domain | E1, the MaKo Copilot: German metering and market-communication assistant (selected for brainstorming 2026-10-13; target user still open) | strongest founder moat (ex-CTO of an MSB), professional users, lower liability, demo-able tools; see [domain-options.md](docs/ideation/domain-options.md) |
| Chat model | TBD | |
| Embeddings | TBD | |
| Vector store | Chroma (persistent, local) | simple and supports metadata filtering |
| Tools | TBD | |
| Dev workflow | superpowers + mattpocock-skills + langchain-skills | skill-per-phase map in `CLAUDE.md` |

## Risks

- **Hallucination outside the KB:** mitigate with a strict system prompt, a score threshold and an "I don't know" fallback
- **Cost blow-up from multi-query + agent loops:** cap agent iterations and show cost per turn
- **Streamlit reruns re-loading the vector store:** cache it with `st.cache_resource`
- **Licensing of KB documents:** record the source and licence of every document
