# Embedding model: local e5, what it cost us, and the case for Qwen

**Status (2026-10-16): switched.** The app embeds with `qwen/qwen3-embedding-8b` via OpenRouter, pinned to the zero-data-retention providers Nebius and DeepInfra (6.7, issues #52–#54). The user revised the licence decision D0 the same day to allow this. Local `intfloat/multilingual-e5-base` stays as the fallback (`EMBEDDING_MODEL`). The measured outcome is in [section 5](#5-outcome-after-the-switch-2026-10-16). This page records:
1. why we chose a local model at the start;
2. the problems that choice caused;
3. why Qwen would be the pick today;
4. how decisions are made in this project;
5. what the switch changed, measured;
6. model vs provider: which companies run Qwen for us, and why only two.

Related records: [`dev-plan.md`](../dev-plan.md) › Decisions (D0, D1, "Chunk size", "Retrieval thresholds") and › Risks › "Low memory kills long background jobs"; the [OpenRouter embeddings research](research/2026-10-16-0909-openrouter-embeddings.md); [evaluation](evaluation.md); [reflection](reflection.md).

---

## 1. The starting choice: a local model (D1, 2026-10-13)

The embedding model turns every passage and every question into a vector, so the vector search can find passages by meaning. BM25 runs next to it and finds exact words and codes.

**Decision:** `intfloat/multilingual-e5-base`, run locally with sentence-transformers.

**The reasons recorded at the time** (dev-plan › Decisions › Embeddings (D1)):

| Reason | Why it mattered |
|---|---|
| **The licensed text stays local** | Decision D0, made the same day: the EDI@Energy guides (AHB/MIG) may be used locally, for the course only. bdew-mako.de forbids reusing them in own products without permission. Embedding locally means the full documents never leave the laptop. |
| **Free and offline** | No cost per passage or per question, and no network call during a search. |
| **Strong German** | The knowledge base is German. A multilingual model also matches English questions to German passages. |
| **Exact codes are handled elsewhere** | BM25 finds codes such as `Z29` or `UTILMD` that embeddings handle poorly, so the embedding model only needs to be good at meaning. |

The alternatives compared at the time are not recorded in the repo; only the decision and its reasons are. The model went into the spec ([design](superpowers/specs/2026-10-13-1254-mako-copilot-design.md) §4) with the `passage:` / `query:` prefixes it expects.

## 2. The problems we ran into

| # | When | Problem | Evidence | What we did |
|---|---|---|---|---|
| 1 | 2026-10-13, Phase 2 | **Silent truncation.** e5 reads at most 512 tokens and cuts the rest without an error. | 2,177 of 4,292 chunks were longer, mostly Markdown tables, which split into many tokens. | Chunks capped at 400 e5 tokens, counted with the model's own tokenizer (Decisions › "Chunk size"). |
| 2 | 2026-10-13, Phase 3 | **Compressed similarity scores.** e5 cosine scores sit in a narrow band, so no threshold separates relevant from off-topic. | Relevant 0.84–0.89, off-topic 0.75–0.83. "Wie backe ich Brot?" scored 0.80, higher than a real English MaKo question. | Cosine became only a noise floor (0.75). The Jev decision model grades every passage and decides relevance (D11, "Retrieval thresholds"). |
| 3 | Every rebuild | **An hour of CPU per ingest.** Every chunker change means re-embedding the whole knowledge base on the laptop's CPU. | 58 min on a fresh clone; 64 min (chunker v4); about 57 min (v6); about an hour, not timed (v7). | Accepted. The ingest skips unchanged documents, but a chunker change rebuilds everything. |
| 4 | 2026-10-14 to 2026-10-16 | **Memory pressure: jobs killed.** Every job that searches the knowledge base loads e5 + PyTorch + Chroma, about 1–2 GB of RAM (an estimate, not measured; the e5 weights alone are 1.1 GB). When the laptop ran critically low on memory while the session was idle, Claude Code stopped these jobs. | Killed 3 times: two re-ingests during 7.8, and the 6.6 retrieval check on 2026-10-15. The detached v7 ingest, the detached e5 baseline chain and the detached Qwen re-ingest (2026-10-16) survived; during the Qwen re-ingest only the small watcher shell was killed, and the laptop was swapping. Full table: dev-plan › Risks › "Low memory kills long background jobs". | Heavy jobs now run as detached processes, one at a time. |
| 5 | 2026-10-15, #49/#51 | **Weak vector recall on a long English question.** For "By when must the previous metering point operator send its device takeover offer?", the passage with the rule ranks **30th–35th by vector search**, while BM25 ranks it 3rd. Broad rewritten queries then outvote it, and Jev promotes a similar-sounding wrong rule. | RAGAs context recall 1.00 → 0.93 after reranking; see [evaluation](evaluation.md) › Reranking and split words. | Fix 6.6 (#51): each list's top 3 hits always reach Jev. Whether a stronger embedding model would also rank the passage higher is **not tested**. |
| 6 | Phase 7 review | **Smaller costs.** The first question loads e5 (about 1 GB) before the empty-knowledge-base check. The ingest fingerprint does not include `EMBEDDING_MODEL`, so changing the model would not re-index. | Deferred review findings M1 and M3. | M3's fingerprint part fixed in #52 before the switch; with Qwen, M1 no longer loads e5. |

Problems 1 and 2 were solved within the design. Problems 3 and 4 are the price of running locally on a memory-tight laptop. Problem 5 may partly come from e5's retrieval quality, but that is unproven.

## 3. If we switched today: why Qwen

On 2026-10-16 we checked which embedding models the course key can use. The research used primary sources (OpenRouter's API and docs, the providers' model cards) and one test call per model with the single word "Lieferbeginn"; the three calls cost $0.00000065 in total. Details and sources: [OpenRouter embeddings research](research/2026-10-16-0909-openrouter-embeddings.md).

The key is the **basic tier**, which offers three embedding models. All three accepted the test call.

| | local e5 (today) | **`qwen/qwen3-embedding-8b`** | `openai/text-embedding-3-large` | `openai/text-embedding-3-small` |
|---|---|---|---|---|
| Multilingual retrieval score (vendor figure, MTEB Multilingual retrieval) | no comparable figure | **70.88** | 59.27 | lower (OpenAI's own MIRACL benchmark: 44.0 vs 54.9 for 3-large) |
| Max input | 512 tokens | 32k | 8,192 | 8,192 |
| Dimensions | 768 | 4,096 (can be shortened) | 3,072 | 1,536 |
| Price per 1M tokens | $0 | **$0.01** | $0.13 | $0.02 |
| Full re-embed (realistic 1.42M tokens / upper bound 3.15M) | $0, about 1 h of CPU | **$0.014 / $0.031** | $0.18 / $0.41 | $0.028 / $0.063 |
| Per question | $0 | ≈ $0.000001 | ≈ $0.00002 | ≈ $0.000002 |
| Data retention on OpenRouter | stays local | all three hosts (Nebius, DeepInfra, SiliconFlow) are on OpenRouter's zero-retention list | zero retention only via Azure | zero retention only via Azure |
| Licence of the model | MIT | Apache-2.0 | proprietary | proprietary |
| Extra work | — | questions need an `Instruct: …\nQuery:` prefix | none | none |

**Why Qwen:**
- **Best multilingual retrieval score** of the three, by a wide margin. This is the vendor's figure; no source gives German-only numbers, so only our own RAGAs set would confirm it.
- **Cheapest.** A full re-embed costs about 3 cents.
- **Zero data retention** on every host OpenRouter routes it to. This matters most for the licensed text.
- **Problem 1 disappears** with a 32k input limit, and a better-separated score range may ease problem 2.

`text-embedding-3-small` would be the simplest to wire up, with no prefixes, but its multilingual score is clearly lower.

**What a switch would fix:** the 1.1 GB of e5 weights and PyTorch leave the laptop's memory for searches, the app and the evaluation (problem 4). *Measured after the switch (2026-10-16): the ingest did **not** get faster (67 min with Qwen), because PDF extraction and chunking, not embedding, take most of its time, and its worker still held ≈ 950 MB. Problem 3 stays.*

**What it would not fix:**
- Chroma, BM25, PDF extraction and the chunk tokenizer still run locally, and the RAGAs scoring still loads e5.
- Every question needs a network call.

**What a switch would cost in total:** about $1.10–2.10. The re-embed is about $0.03, the 51 live tests about $0.05, and the RAGAs run that proves the quality about $1–2 (mostly the judge).

**The condition that gates it: licence D0.** A remote embedding model receives all 6,294 passages, including the licensed EDI@Energy text. Today the answer model and Jev see only the handful of passages retrieved for each question. D0 and D1 have to be revised before a switch, by the user.

**Our recommendation:** keep e5 for the course. Run heavy jobs detached, one at a time, which already worked for the v7 ingest. Choose Qwen if the memory problem keeps blocking work, or for a product version, once D0 allows sending the text to a zero-retention provider.

**What a switch would involve:**
1. The user revises D0/D1.
2. Fix the ingest fingerprint to include the embedding model (finding M3).
3. Add an OpenRouter embedding class with Qwen's query prefix (`src/rag/embeddings.py`), and use a new Chroma collection, because the vector size changes.
4. Re-ingest.
5. Recalibrate the 0.75 noise floor, or drop it and leave relevance to Jev.
6. Run the retrieval check, the live tests and RAGAs against the current baseline. Success means recall 1.00, precision ≥ 0.83, faithfulness not lower. *(Written before 6.6. The plan then set the criteria against the 6.6 run: precision ≥ 0.89 and faithfulness at most 0.02 below 0.94; see section 5.)*

## 4. How we make decisions in this project

The same loop produced D1 in 2026-10 and the Qwen recommendation now:

1. **One decision at a time, made by the user.** Options are laid out with their trade-offs, written to a Markdown file in the repo when there are several. The user picks. Design questions are never bundled.
2. **Facts from primary sources.** Licences, regulations, library APIs and model capabilities are checked against the owning source (official docs, the API itself, model cards) with the research skill. The findings are saved under [`docs/research/`](research/), each claim cited, and marked as verified by API call, from docs, or estimated.
3. **Licence and data first.** D0 (where the licensed text may go) gates every choice that moves data. Here it decides whether Qwen can be used at all.
4. **Measure, don't assume.** A change is judged by evidence set up before it runs:
   - offline unit tests, written test-first;
   - a free retrieval check on known questions (`eval/check_retrieval.py`);
   - 51 live tests against the real models;
   - the RAGAs evaluation on 15 golden questions.

   Success criteria are written down *before* the run (for example "precision > 0.71 with recall 1.00"), so a result can't be argued into a success afterwards.
5. **Stop rules.** For tuning, the user and the agent agree on "one try": if the measured goal is missed, the result is documented honestly and the work stops, rather than tuning against 15 questions until they pass.
6. **Record everything.** Each decision gets a row in dev-plan › Decisions with its date and reason; each task gets a GitHub issue, mirrored in both repos; problems go to Risks or the deferred findings. When a later finding contradicts an earlier decision, the decision is updated, not silently replaced.
7. **Independent review.** After each phase, a fresh reviewer on the most capable model checks the work against the plan. Critical and Important findings are fixed test-first before moving on.

**Applied to the embedding model:**

| Step | D1 (2026-10-13) | Revisit (2026-10-16) |
|---|---|---|
| Trigger | the design needs an embedding model | jobs killed by low memory, a recall miss, an hour per ingest |
| Facts | licence research for D0 | OpenRouter API, model cards, one test call per model, the key's allowed models (supplied by the user) |
| Gate | D0: licensed text stays local | the same D0, now the deciding constraint |
| Options | (not recorded) | keep e5; Qwen; 3-large; 3-small (advanced-tier models not available) |
| Decision | user: local e5 | recommendation: Qwen if switching; switch not yet decided |
| Proof | later measured by tests and RAGAs | would be: retrieval check, live tests, RAGAs against the current baseline |

## 5. Outcome after the switch (2026-10-16)

| | e5 (run `20261016-074049`) | Qwen (run `20261016-091922`) |
|---|---|---|
| Context recall | 1.00 | **1.00** |
| Context precision | 0.89 | **0.91** |
| Faithfulness | 0.94 | 0.93 |
| Answer relevancy | 0.93 | 0.86 with Qwen embeddings; 0.93 in a re-score of the same answers with e5 (not committed), so a scale change, not worse answers |
| Top-1 cosine, on-topic vs off-topic | overlapping (0.84–0.89 vs 0.75–0.83, 2026-10-13) | separated: 0.64–0.83 vs 0.31–0.49; noise floor 0.50 |
| Time to collect 15 answers (`collect_seconds`) | 168 s (≈ 11 s per question) | 453 s (≈ 30 s per question); the retrieval check's uncommitted logs showed ≈ 4 s vs ≈ 8–9 s per search |
| Ingest | ≈ 1 h | 67 min; worker ≈ 950 MB |
| e5 loaded by the app, searches, evaluation | yes (≈ 1–2 GB) | no |

**What was right in the plan:** quality met all three success criteria (faithfulness 0.93 is 0.01 below e5, within the agreed 0.02), and the score floor works for the first time.

**What was wrong:** the ingest did not get faster. PDF extraction and chunking take most of its hour, not embedding, so problem 3 stays and the ingest still needs to run on its own.

**New costs:**
- answers take longer: about 30 s instead of 11 s per question in the RAGAs collection run;
- the app needs the network; when OpenRouter fails, searches fall back to BM25 and say so in the RAG steps.

**Next ideas:**
- embed all queries of one search in a single API call (today one call per query);
- measure the app's memory with Qwen, to confirm the saving outside the ingest.

---

## 6. Model vs provider: who runs Qwen

Two separate choices were made, and they are easy to mix up:
1. **Which model:** Qwen3-Embedding-8B, against OpenAI's text-embedding-3-large and -small ([section 3](#3-if-we-switched-today-why-qwen)).
2. **Which provider runs it:** OpenRouter does not run models itself. It forwards each request to a **provider**, a company that runs the model on its own servers. Alibaba publishes the Qwen weights but does not host them on OpenRouter.

Three providers serve the same Qwen model on OpenRouter ([research › 6](research/2026-10-16-0909-openrouter-embeddings.md)):

| Provider | Zero data retention | Precision | Price per 1M tokens | Decision |
|---|---|---|---|---|
| **Nebius** | yes | full | $0.01 | **allowed, tried first** (it served the test call) |
| **DeepInfra** | yes | full | $0.01 | **allowed, the backup** |
| SiliconFlow | yes | **fp8** (compressed weights, slightly different numbers) | $0.04 | **excluded** |

**Why SiliconFlow is excluded.** Vector search only works if passages (embedded at ingest) and questions (embedded at search time) come from **the same weights**. If the ingest ran on Nebius and a later question on SiliconFlow's compressed version, the vectors would no longer be quite comparable, and the scores would drift without any error.

**Why providers are pinned at all: the licence (D0).** The embedding model receives *all* 6,294 passages, including the licensed EDI@Energy text; the answer model and Jev see only the few passages retrieved per question. D0, as revised on 2026-10-16, allows this only through providers on OpenRouter's **zero-data-retention** list: providers that neither store nor train on the data. The OpenAI models would have qualified only when routed via Azure, one more point against them in section 3.

**How the code enforces it** (`src/rag/embeddings.py`):

```python
PROVIDER_ROUTING = {"order": ["nebius", "deepinfra"], "allow_fallbacks": False,
                    "data_collection": "deny", "zdr": True}
ALLOWED_PROVIDERS = ("Nebius", "DeepInfra")
```

| Setting | Effect |
|---|---|
| `order` | try Nebius, then DeepInfra |
| `allow_fallbacks: False` | never route anywhere else, even when both are down |
| `data_collection: "deny"`, `zdr: True` | only providers that keep no data |
| `ALLOWED_PROVIDERS` | after every response the code checks who actually answered; anyone else raises an error ("fails closed"), so licensed text never lands in the store from an unvetted host |

**What happens when the pin bites:**
- **At search time**, the error is caught: the search continues with **BM25 only** and the RAG steps say so (#53).
- **At ingest**, the error stops the run; `index_state.json` keeps the documents already done, so a re-run resumes.
- **If a provider is renamed** on OpenRouter, the check fails closed too, so searches drop to BM25 until `ALLOWED_PROVIDERS` is updated. DeepInfra's display name has not yet been seen in a live response (dev-plan › Deferred review findings, 6.7).

Tests: `tests/test_embeddings.py` checks the routing pin (`test_allowed_providers_match_the_routing_pin`) and that a response from another provider fails closed (`test_a_response_from_another_provider_fails_closed`).
