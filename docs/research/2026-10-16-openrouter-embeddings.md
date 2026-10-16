# OpenRouter embedding models as a replacement for local e5: research notes (2026-10-16)

The question: which embedding models can this project's OpenRouter key use in place of the local `intfloat/multilingual-e5-base` (D1)? What would a switch cost? What would it change in the repo, and what would it mean for the licence decision D0?

**Method.**
- **(API)** I called OpenRouter's API with the course key and saved the responses outside the repo:
  - `GET /api/v1/embeddings/models`
  - `GET /api/v1/models?output_modalities=embeddings`
  - `GET /api/v1/models/user`
  - `GET /api/v1/models/{id}/endpoints` per candidate
  - `GET /api/v1/endpoints/zdr`
  - `GET /api/v1/key`
  - the public OpenAPI spec `https://openrouter.ai/openapi.json`
  - one `POST /api/v1/embeddings` per basic-tier model, with input `"Lieferbeginn"` and nothing else
- **(docs)** Facts from the providers' own pages, each cited with its URL.
- **(estimate)** My arithmetic or interpretation.

No knowledge-base text left the laptop. I read `data/vectorstore/chunks.jsonl` locally, and only its character counts.

**Allow-list.** The user supplied the course key's model allow-list. The key is on the **basic tier**, and its embedding models are `text-embedding-3-small`, `text-embedding-3-large` and `qwen3-embedding-8b`. The key-scoped listing cannot answer the question. **(API)** `GET /api/v1/models/user` returned 52 chat models and **zero** embedding models; it also lists `anthropic/claude-haiku-5.5`, which the guardrail blocks. The test calls below are therefore the evidence for "allowed".

**Money spent:** $0.00000065 in total, from three test calls (per-call `usage.cost` in the responses). **(API)** `/key` usage stayed at $7.290818114 before and after (sub-cent costs did not show up there). $7.71 of the $15 limit remains.

---

## Short answer

**If a switch were required: `qwen/qwen3-embedding-8b`.**
- **Retrieval quality:** it has the best multilingual retrieval figure of the three allowed models: 70.88 on MTEB (Multilingual) retrieval, against 59.27 for `text-embedding-3-large`.
- **Cost:** it is also the cheapest at $0.01 per 1M tokens, so re-embedding the whole knowledge base costs about $0.01–0.03.
- **Data retention:** all three of its OpenRouter hosts (Nebius, DeepInfra, SiliconFlow) are on OpenRouter's Zero-Data-Retention list.
- **Weights:** they are open (Apache-2.0), so it could be self-hosted later.

**Caveats:**
- The 70.88 comes from Qwen's own model card.
- Queries need an `Instruct: …\nQuery:` prefix; the card estimates a 1–5 % retrieval loss without it.
- It returns 4,096 dimensions by default.
- No figure is available for German regulatory tables in particular, so a RAGAs re-run on our 15 questions would be the actual test.

**Low-friction alternative: `openai/text-embedding-3-small`.**
- It needs no prefixes and works with plain `OpenAIEmbeddings`.
- It costs $0.02 per 1M tokens.
- But OpenAI's own multilingual figure (MIRACL 44.0) is far below `-large` (54.9), and its ZDR route goes through Azure only.

**A switch is not free in licence terms (D0).** An API model sends **every** passage of the knowledge base, including the BDEW-licensed EDI@Energy AHB/MIG text, to a third-party host via OpenRouter. D1 chose local embeddings precisely so that "licensed text stays local". The user would have to revise D0/D1 before any switch; see §6.

**Why consider it at all:** memory on the dev laptop (§5). The switch removes the e5 model's ≈ 1.1 GB of weights and the CPU embedding time. It does not remove Chroma, BM25, PDF extraction or the network round-trips.

---

## Summary

| # | Question | Answer | Source | Confidence |
|---|---|---|---|---|
| 1 | Embeddings API on OpenRouter? | Yes: `POST https://openrouter.ai/api/v1/embeddings`, with an OpenAI-shaped response (`object: "list"`, `data[].embedding`, `usage`). The request schema has `model`, `input`, `dimensions`, `encoding_format`, `input_type`, `provider`, `user`. | API (test calls, `openapi.json`); docs | verified |
| 2 | Usable from LangChain? | `OpenAIEmbeddings(base_url="https://openrouter.ai/api/v1", check_embedding_ctx_length=False)`. The flag makes LangChain send raw text instead of tiktoken token arrays, as its own docstring advises for OpenRouter. | `langchain_openai` 1.7.1 source (installed) | docs-verified; not run |
| 3 | Models listed | 33 in `/embeddings/models` (37 with the `:batch` variants in `/models?output_modalities=embeddings`) | API | verified |
| 4 | Allowed for this key | `openai/text-embedding-3-small`, `openai/text-embedding-3-large` and `qwen/qwen3-embedding-8b`: all three returned HTTP 200 | API (one call each) | verified |
| 5 | Best German/multilingual retrieval among allowed | `qwen/qwen3-embedding-8b` (MTEB Multilingual retrieval 70.88 vs 59.27 for 3-large) | docs (Qwen model card) | vendor figure |
| 6 | Re-embed cost (whole KB) | ≤ $0.03 (Qwen), ≤ $0.06 (3-small), ≤ $0.41 (3-large) at the 3.1M-token upper bound | API prices; estimate | estimate |
| 7 | Licence (D0) | All licensed passages would leave the laptop: an OpenRouter decision for D0/D1 | `dev-plan.md`, `data/raw/SOURCES.md` | — |

---

## 1. The OpenRouter embeddings API

- **Endpoint.** `POST /embeddings` under `https://openrouter.ai/api/v1`. `input` is a string or an array of strings, used for batching. The `provider` object takes `order`, `allow_fallbacks` and `data_collection`. **(docs)** https://openrouter.ai/docs/api/reference/embeddings
- **Listing.** `GET /api/v1/embeddings/models`. **(docs)** same page; **(API)** it returned 33 models.
- **Request schema.** `openapi.json`, path `/embeddings`, has these properties. **(API)**
  - `dimensions`: "The number of dimensions for the output embeddings"
  - `encoding_format`
  - `input`: "Text, token, or multimodal input(s)"
  - `input_type`: "e.g. search_query, search_document"
  - `model`, `provider`, `session_id`, `trace`, `user`

  The docs page mentions neither `dimensions` nor `input_type`. **Untested:** whether either is passed through for our three models. Every candidate's endpoint listing shows `supported_parameters: []`.
- **Response shape (API, test call).**
  - `{"object":"list","data":[{"object":"embedding","embedding":[…],"index":0}],"model":…,"usage":{"prompt_tokens":4,"total_tokens":4,"cost":…},"provider":"OpenAI","id":"gen-emb-…"}`
  - This matches OpenAI's embeddings response, plus OpenRouter's `cost` and `provider` fields.
- **LangChain.** The installed `langchain_openai` 1.7.1 (`.venv/Lib/site-packages/langchain_openai/embeddings/base.py`, docstring around line 165) says: "OpenAI-compatible APIs (e.g. OpenRouter, Ollama, vLLM): set `check_embedding_ctx_length=False` to send raw text instead of tokens (which many providers don't support)". By default, LangChain tokenises with tiktoken and sends token arrays. **Not run end-to-end here**, since only raw-HTTP test calls were made.
- **Rerank.** `openapi.json` also has a `/rerank` path. Rerank models are listed in `/models?output_modalities=all`; see §4.

## 2. Comparison (basic tier, plus the current baseline)

| | **local e5 (now)** | **openai/text-embedding-3-small** | **openai/text-embedding-3-large** | **qwen/qwen3-embedding-8b** |
|---|---|---|---|---|
| OpenRouter id (API) | — (`intfloat/multilingual-e5-base`, local) | `openai/text-embedding-3-small` | `openai/text-embedding-3-large` | `qwen/qwen3-embedding-8b` |
| Key allows it (API) | n/a | **yes**, HTTP 200 | **yes**, HTTP 200 | **yes**, HTTP 200 |
| Served by (API: endpoints / test call) | laptop | OpenAI, Azure (test call: OpenAI) | OpenAI, Azure (test call: OpenAI) | Nebius, DeepInfra, SiliconFlow (fp8) (test call: Nebius) |
| Dimensions | 768 (docs) | 1,536 (API test; docs), shortenable via `dimensions` (docs) | 3,072 (API test; docs), shortenable (docs) | 4,096 (API test; docs); MRL 32–4,096 (docs) |
| Max input tokens | 512, longer text truncated (docs) | 8,192 (API listing; docs) | 8,192 (API listing; docs) | 32k (docs); 32,768–40,960 per host (API) |
| Price per 1M tokens (API listing) | $0 | $0.02 | $0.13 | $0.01 (Nebius, DeepInfra); $0.04 (SiliconFlow) |
| Multilingual retrieval (docs) | no figure on the same benchmark found; Mr. TyDi MRR@10 avg 65.9 (no German in Mr. TyDi) | MIRACL avg 44.0 (OpenAI) | MIRACL avg 54.9 (OpenAI); MTEB (Multilingual) mean 58.93, retrieval 59.27 (per Qwen card) | MTEB (Multilingual) mean **70.58**, retrieval **70.88** (Qwen card) |
| Prefixes / input types (docs) | `query: ` / `passage: ` required | none | none | queries: `Instruct: {task}\nQuery:{q}`; documents: none; instruction in English recommended |
| Cosine behaviour (docs) | compressed to ≈ 0.7–1.0 (card FAQ 3) | unit-length vectors, cosine recommended | same | (not stated) |
| Data policy | stays local | OpenAI API: no training by default, abuse logs up to 30 days, `/v1/embeddings` ZDR-eligible (docs); on OpenRouter's ZDR list via **Azure only**, not OpenAI-direct (API) | same as 3-small | all three hosts on OpenRouter's ZDR list (API) |
| Licence of weights | MIT | proprietary | proprietary | Apache-2.0 |

**How to read the quality row:**
- The figures do not share a benchmark.
  - The OpenAI MIRACL averages come from OpenAI's announcement. Its direct fetch returned HTTP 403, so the numbers were confirmed against it through a search summary only.
  - The MTEB (Multilingual) numbers come from Qwen's card ("retrieved from the MTEB leaderboard on May 24th, 2025").
- The only like-for-like comparison is in the Qwen table: Qwen3-8B 70.88 against text-embedding-3-large 59.27 on retrieval. Neither multilingual-e5-base nor 3-small appears in that table.
- No source gives a German-only retrieval figure for any of the four models.

Sources:
- OpenAI dimensions, max input, normalisation: https://developers.openai.com/api/docs/guides/embeddings (table: 3-small MTEB 62.3 %, 3-large 64.6 %, max input 8,192; "OpenAI embeddings are normalized to length 1")
- MIRACL 44.0 / 54.9 (vs ada-002 31.4): https://openai.com/index/new-embedding-models-and-api-updates/
- OpenAI data policy: https://developers.openai.com/api/docs/guides/your-data (`/v1/embeddings` | not used for training | 30 days abuse monitoring | ZDR-eligible: Yes)
- Qwen3-Embedding-8B: https://huggingface.co/Qwen/Qwen3-Embedding-8B
- multilingual-e5-base: https://huggingface.co/intfloat/multilingual-e5-base (768 dims, 512-token truncation, prefixes required "otherwise you will see a performance degradation", FAQ 3 on the 0.7–1.0 score range)
- ZDR: https://openrouter.ai/docs/guides/features/zdr; `GET /api/v1/endpoints/zdr`

## 3. Estimated costs

The prices are from the API listing, and the per-call costs were confirmed by the test calls' `usage.cost`. Everything else is an estimate.

**Token assumptions:**
- **Upper bound:** 6,294 chunks × 500 tokens ≈ 3.15M tokens.
- **Realistic:** `chunks.jsonl` holds 6,294 chunks with 4,960,673 characters in total (mean 788, median 798, max 2,073; the stored text includes the heading prefix). At ≈ 3.5 chars/token for German that is ≈ 1.42M tokens. Treat this as a floor: the AHB/MIG Markdown tables tokenise denser than prose (the e5 tokenizer showed this in the chunk-size decision), and each provider uses a different tokenizer.
- **Per question:** up to 4 multi-query queries × ~30 tokens = 120 tokens.
- **One RAGAs run (15 questions):** retrieval in `eval.collect` is 15 × 120 = 1,800 tokens. If `eval/score.py`'s answer-relevancy embeddings switched too, add about another 1,800 tokens (3 generated questions + the original, per sample). That makes ≈ 3,600 tokens in total.

| | One-time re-embed (realistic, 1.42M) | One-time re-embed (upper, 3.15M) | Per question (120 tok) | One RAGAs run (≈ 3,600 tok) | Other costs |
|---|---|---|---|---|---|
| local e5 | $0 | $0 | $0 | $0 | ≈ 1–2 GB RAM per job; ≈ 1 h CPU ingest (dev-plan Risks) |
| 3-small ($0.02) | $0.028 | $0.063 | $0.0000024 | $0.00007 | network per query |
| 3-large ($0.13) | $0.18 | $0.41 | $0.000016 | $0.0005 | network per query; 3,072-dim index |
| qwen3-8b ($0.01) | $0.014 | $0.031 | $0.0000012 | $0.00004 | network per query; 4,096-dim index; SiliconFlow at $0.04 if routed there |

Even 3-large stays below half a dollar for a full re-embed. Embedding cost is negligible next to the answer and judge models; a RAGAs judge run costs ≈ $1–2.

## 4. Advanced tier (not available to this key), and rerankers

Embedding models on the advanced tier:
- **`google/gemini-embedding-2`:** $0.20 per 1M, 8,192 tokens, multimodal, served by Google / Google AI Studio. The ZDR list shows Vertex EU/US/global endpoints. **(API)**
- **`mistralai/mistral-embed-2312`:** $0.10 per 1M, 8,192 tokens, 1,024 dims according to its listing text, served by Mistral. The ZDR list shows `mistral/eu` and `mistral/zdr` endpoints. **(API)**

No test calls were made to these, per the allow-list.

**Rerankers:** `cohere/rerank-4-pro` and `cohere/rerank-4-fast` (advanced tier) are listed under `/models?output_modalities=all`, with a token price of $0. Per-search pricing is not in the listing. OpenRouter exposes them through `POST /rerank` (`openapi.json`). **(API)** This matters for the ranking work (#49 / #51): a cross-encoder reranker could take over Jev's *ranking* role, though not its guard role, without loading a local model. It is not reachable on the basic tier. `qwen/qwen3-reranker-8b` is also listed; its tier is unknown and it was not tested.

## 5. Why consider a switch: low memory on the dev laptop

Every job that loads e5 and the Chroma store holds ≈ 1–2 GB of RAM: the ingest, `eval.check_retrieval`, `eval.collect`, the live tests and the app. The e5 weights alone are 1.1 GB. Claude Code's low-memory reaper stops idle background shells, and it has killed jobs three times: the two 7.8 re-ingests (2026-10-14/15) and the 6.6 retrieval check (2026-10-15, #51). Details and the workarounds are in [`dev-plan.md` › Risks › "Low memory kills long background jobs"](../../dev-plan.md#risks).

**What an API embedding model would remove (estimate):**
- the ≈ 1.1 GB of e5 weights, and with them the PyTorch / sentence-transformers runtime, in the app, the live tests and `eval.collect` / `eval.check_retrieval`;
- the CPU time for embedding 6,294 chunks during ingest. A batched API ingest of ≈ 1.4M tokens should take minutes, though this is not measured.

**What it would not remove:**
- the Chroma store and its HNSW index, which grows with the dimension count (≈ 6,294 × dims × 4 B: 19 MB for 768, 39 MB for 1,536, 77 MB for 3,072, 103 MB for 4,096, before index overhead);
- the BM25 corpus;
- PDF extraction with `pymupdf4llm` during ingest;
- the chunker's `transformers` tokenizer (`src/rag/chunking.py` loads the e5 tokenizer to enforce the 400-token cap; it needs the tokenizer files only, not the model weights);
- `eval/score.py`'s local e5, unless that is switched too;
- network round-trips. Every question then needs an embedding call, which adds latency, a new failure mode (provider down, rate limit) and a dependency on the key's budget.

## 6. Licence implication (D0) — the decision that gates any switch

- **The licence.** `data/raw/SOURCES.md` marks the six EDI@Energy files (UTILMD, MSCONS, APERAK AHB/MIG, Prüfidentifikatoren) as "© BDEW / Energie Codes und Services GmbH; no licence granted; local use for the course only, not redistributed". D1 picked local e5 because "licensed text stays local (fits D0)".
- **What a remote embedding model does.** It sends **all** 6,294 passages, including every AHB/MIG passage, to a third party:
  - For the OpenAI models, that is OpenRouter → OpenAI, or Azure if ZDR is enforced.
  - For Qwen it is OpenRouter → **Nebius, DeepInfra or SiliconFlow**. Alibaba/Qwen publishes the weights but does not host these endpoints on OpenRouter, so it never receives the text.
- **What already leaves today.** The answer model (`openai/gpt-6-luna`) and Jev already receive the top-k retrieved passages as prompt context on every question. The embedding switch would differ in scale: the whole licensed corpus in one go, instead of a handful of passages per question.
- **Mitigations (partial).**
  - Enforce ZDR per request with `provider: {"zdr": true}`, or account-wide; OpenRouter itself retains no prompts unless prompt logging is opted into. **(docs)** https://openrouter.ai/docs/guides/features/zdr
  - Pin the provider with `provider.order` + `allow_fallbacks: false`, so that documents and queries are embedded by the same deployment (SiliconFlow serves Qwen at fp8).
  - **Untested:** whether the course guardrail allows the Azure route that ZDR would force for the OpenAI models.
  - Neither measure grants a licence. Whether ZDR processing counts as "use for the course only" is for the user to decide, not research.

## 7. What switching would entail in this repo

| File | Change |
|---|---|
| `src/rag/embeddings.py` | Add an OpenRouter-backed class next to `E5Embeddings`, e.g. `OpenAIEmbeddings(model=…, base_url="https://openrouter.ai/api/v1", api_key=…, check_embedding_ctx_length=False)`. For Qwen, wrap `embed_query` to prepend `Instruct: Given a question about German energy-market communication, retrieve passages that answer it\nQuery:`; `embed_documents` stays unprefixed. For the OpenAI models, no prefixes. |
| `src/rag/store.py` | `open_store` always builds `E5Embeddings(s.embedding_model)`; it needs a factory that picks the class by model id. A new dimension count (768 → 1,536 / 3,072 / 4,096) cannot share the existing Chroma collection, so use a new persist dir or collection name per model. |
| `src/config.py` | `embedding_model` setting (already there); `retrieval_min_score = 0.75` must be **recalibrated**. It was set on e5's compressed 0.7–1.0 range (relevant 0.84–0.89, off-topic 0.75–0.83). OpenAI and Qwen cosine distributions differ, so repeat the 2026-10-13 calibration, or drop the floor and let Jev do the filtering. `.env.example` mirrors the settings. |
| `src/rag/ingest.py` | The fingerprint is `pdf | manifest entry | CHUNKER_VERSION`, without `EMBEDDING_MODEL` (known minor M3). As written, a model switch would **skip** every file as unchanged and leave e5 vectors in place. Add the model id to the fingerprint (or rebuild into a fresh store). The chunks themselves need not change, so BM25 stays as is. |
| `src/rag/chunking.py` | `E5_MODEL`'s tokenizer enforces the 400-token cap. That cap no longer guards against truncation (8k / 32k limits), but it still sets retrieval granularity and the row-level chunks of 7.8. Keep it, so that only embeddings change and RAGAs results stay comparable. |
| `eval/score.py` | `E5RagasEmbeddings` (answer relevancy) still loads e5. Either keep it, so scores stay comparable with earlier runs but e5 is still loaded during scoring, or switch it too. |
| `app.py` / error handling (5.4) | An embedding call can now fail on every question: map OpenRouter errors for it the same way as for chat calls. |
| Tests | Unit tests use fake embeddings and should be unaffected. Add a test for the Qwen query prefix and the fingerprint change. Live tests (51) and a RAGAs re-run are the acceptance check. |
| Ingest run | Re-embed 6,294 chunks (§3, ≤ $0.41); the batch size against provider limits is untested (`OpenAIEmbeddings` default `chunk_size=1000` inputs per request, `langchain_openai` 1.7.1 `embeddings/base.py` line 260). |

**Order if the user approves:**
1. Revise D0/D1.
2. Fix the fingerprint.
3. Add the embeddings class and factory.
4. Ingest into a fresh store.
5. Recalibrate `retrieval_min_score`.
6. Run the live tests and RAGAs, comparing against 1.00 / 0.94 / 0.65 / 1.00 (or the latest #51 figures).

## 8. Test calls (API)

One request per model, `{"model": <id>, "input": "Lieferbeginn"}`, on 2026-10-16:

| Model | HTTP | Served by | Dims | Tokens | `usage.cost` |
|---|---|---|---|---|---|
| `openai/text-embedding-3-small` | 200 | OpenAI | 1,536 | 4 | $0.00000008 |
| `openai/text-embedding-3-large` | 200 | OpenAI | 3,072 | 4 | $0.00000052 |
| `qwen/qwen3-embedding-8b` | 200 | Nebius | 4,096 | 5 | $0.00000005 |

Total: $0.00000065. None of the three was blocked by the guardrail.

## Open / untested

- Pass-through of `dimensions` and `input_type` for the three models.
- Whether the guardrail allows Azure (the OpenAI ZDR route).
- Batch limits per provider.
- Actual retrieval quality on our German tables (only a RAGAs re-run can show it).
- Per-search price of the rerankers.
