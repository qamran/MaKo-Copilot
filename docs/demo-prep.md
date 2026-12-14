# Demo Prep

> Short answers to questions likely to come up in the project review. The demo script itself is in [presentation-guide.md](presentation-guide.md).

**Last updated:** 2026-10-20

## Where is the vector database?

It's a local **Chroma** database under `data/vectorstore/`. Git ignores this folder.

| File | What it holds |
|---|---|
| `chroma/` (≈ 322 MB) | The Chroma database. Each embedding model has its own collection, because the vector sizes differ (Qwen 4,096, e5 768): `mako_kb__qwen-qwen3-embedding-8b` (current) and `mako_kb` (e5, the local fallback). Each collection holds 6,294 chunks with metadata (`file`, `doc_type`, `message_type`, `section`, `page`, …). |
| `chunks.jsonl` (≈ 8 MB) | The same chunks as text; the BM25 keyword index is built from it. |
| `index_state.json` | One fingerprint per source (PDF + manifest entry + chunker version), so a re-ingest only redoes what changed. |

The ingest fills it (`uv run python -m src.rag.ingest`), and [src/rag/store.py](../src/rag/store.py) opens it (`open_store`, cosine space).

## How does the LLM use it?

The LLM never accesses Chroma directly. It can only call the tool `search_kb` ([src/rag/search_tool.py](../src/rag/search_tool.py)), and the tool does the retrieval:

1. The agent ([src/agent.py](../src/agent.py)) decides to search. Its prompt tells it to call `search_kb` before answering any rule, process, deadline or format question.
2. The model writes the tool call: `query` plus optional filters (`message_type`, `doc_type`, `format_version`) checked against a Pydantic schema.
3. `search()` in [src/rag/retriever.py](../src/rag/retriever.py) runs the pipeline:
   - query translation: the question plus up to 3 rewrites;
   - structured filters: a Chroma `where` clause and a BM25 pre-filter, retried once without filters if nothing matches;
   - vector and BM25 search for each query, fused with RRF;
   - Jev grades about 15 candidates, and the best `k` are kept, at most 2 per process step.
4. The tool returns numbered passages inside `<quelle>` blocks to the LLM, plus an artifact with the queries, filters, scores and grades for the **RAG steps** and **Fundstellen** expanders.
5. The model answers only from those passages and cites them as `[n]`. It can search up to **Searches per question** times (default 4).

## Is the database search a call through OpenRouter?

**The search itself isn't, but the steps around it are.** The Chroma similarity search, BM25 and RRF run on the laptop. Chroma needs a query vector, though, and the Qwen embedding model that creates it runs through OpenRouter.

| Step | Where it runs | Calls |
|---|---|---|
| Input guard (injection + topic check) | OpenRouter, Jev (`typesafe/jev-1.13`) | 1 per message |
| Choosing tools, writing the answer | OpenRouter, answer model (`openai/gpt-6-luna`) | 1 per agent step |
| Query rewriting | OpenRouter, helper model (`openai/gpt-6-luna`) | 1 per search |
| Embedding each query | OpenRouter, `qwen/qwen3-embedding-8b`, only Nebius or DeepInfra (zero data retention) | 1 per query, so up to 4 per search |
| Vector search in Chroma | **local** | – |
| BM25 keyword search, RRF fusion | **local** | – |
| Relevance grading of the candidates | OpenRouter, Jev | 1 per search |

So one answered question makes several OpenRouter calls. These calls explain why a search takes several seconds ([presentation-guide › Demo script](presentation-guide.md#demo-script-about-10-minutes)).

**If asked "could it run offline?":** only partly. Setting `EMBEDDING_MODEL=intfloat/multilingual-e5-base` makes the embeddings local (e5 loads about 1 GB into memory). The chat, helper and Jev calls always go through OpenRouter, as the course requires ([embedding-model decision](embedding-model-decision.md)).
