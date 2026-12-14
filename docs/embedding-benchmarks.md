# Embedding benchmarks: the knowledge base in numbers

What is in the vector store, how big it is, and how well retrieval performs. Counted from `data/vectorstore/chunks.jsonl` on 2026-10-22 (chunker v7, embeddings `qwen/qwen3-embedding-8b`). The benchmark figures come from the documents linked in each section.

## Knowledge base at a glance

| | |
|---|---|
| Documents | 12 PDFs (local only, not in git); URL, version and licence per file in [SOURCES.md](../data/raw/SOURCES.md) |
| Pages | ≈ 2,430 |
| Chunks | 6,294 |
| Text | ≈ 5.0 million characters |
| Chunk length | median 798 characters, mean 788, min 67, max 2,073; at most 400 e5 tokens per body ([Decisions › Chunk size](../dev-plan.md#decisions)) |
| Source PDFs | 40 MB (`data/raw/`) |
| Vector store | 322 MB (`data/vectorstore/chroma/`, two collections: Qwen in use, e5 as the local fallback) |
| BM25 corpus | 7.9 MB (`data/vectorstore/chunks.jsonl`) |

## Per document

Sorted by chunk count. *Pages* is the highest page number that has a chunk, so cover pages or appendices without text may be missing.

| File | Type | Pages | Chunks | Characters | PDF size |
|---|---|---:|---:|---:|---:|
| `utilmd-ahb-strom-2-2.pdf` | ahb | 944 | 2,301 | 1,950,928 | 9.8 MB |
| `utilmd-mig-strom-s2-2.pdf` | mig | 536 | 1,241 | 780,519 | 4.4 MB |
| `mabis.pdf` | festlegung | 292 | 578 | 385,053 | 9.6 MB |
| `pruefidentifikatoren-4-0.pdf` | overview | 83 | 491 | 490,201 | 3.3 MB |
| `mscons-ahb-3-2.pdf` | ahb | 156 | 474 | 385,244 | 4.3 MB |
| `gpke-teil2.pdf` | festlegung | 115 | 376 | 261,588 | 3.3 MB |
| `wim-teil1.pdf` | festlegung | 90 | 260 | 188,950 | 3.4 MB |
| `msbg.pdf` | law | 46 | 180 | 206,982 | 0.3 MB |
| `mscons-mig-2-5.pdf` | mig | 51 | 138 | 74,724 | 0.9 MB |
| `aperak-ahb-1-1.pdf` | ahb | 55 | 132 | 120,693 | 1.2 MB |
| `gpke-teil1.pdf` | festlegung | 32 | 71 | 81,200 | 0.5 MB |
| `aperak-mig-2-2.pdf` | mig | 27 | 52 | 34,591 | 0.6 MB |
| **Total** | | **≈ 2,430** | **6,294** | **≈ 4,960,673** | **≈ 40 MB** |

UTILMD's AHB and MIG hold 56% of all chunks.

## Retrieval quality (RAGAs)

15 golden questions, answer model `openai/gpt-6-luna`, judge `anthropic/claude-sonnet-5.5`. Details, all seven runs and the limits of the numbers: [evaluation](evaluation.md).

| Metric | Qwen (run `20261016-091922`) |
|---|---|
| Faithfulness | 0.93 |
| Answer relevancy | 0.86 (0.93 when the same answers are re-scored with e5 embeddings: a scale change, not worse answers) |
| Context precision | 0.91 |
| Context recall | 1.00 |

## Qwen vs e5

From the [embedding-model decision](embedding-model-decision.md) › 5. Outcome after the switch.

| | e5 (local, run `20261016-074049`) | Qwen via OpenRouter (run `20261016-091922`) |
|---|---|---|
| Context recall | 1.00 | 1.00 |
| Context precision | 0.89 | 0.91 |
| Faithfulness | 0.94 | 0.93 |
| Top-1 cosine, on-topic vs off-topic | overlapping (0.84–0.89 vs 0.75–0.83) | separated (0.64–0.83 vs 0.31–0.49); noise floor 0.50 |
| Time per question (eval collection) | ≈ 11 s | ≈ 30 s |
| Ingest | ≈ 1 h | 67 min; worker ≈ 950 MB |
| Model loaded in memory by the app | yes (≈ 1–2 GB) | no |

## How the chunk count evolved

From [dev-plan › Decisions › Chunk size](../dev-plan.md#decisions):

| Date | Change | Chunks |
|---|---|---:|
| 2026-10-13 | 400-token cap (the 1,400-character cap truncated half the chunks) | 7,268 |
| 2026-10-14 | HTML tags removed at extraction (chunker v4, #46) | 5,884 |
| 2026-10-15 | one chunk per process-table step (chunker v6, #48) | 6,303 |
| 2026-10-15 | words split at a table-cell line break joined (chunker v7, #50) | 6,294 |

## Reproduce the counts

The table above comes from the chunk file the ingest writes. Each line holds one chunk (`id`, `text`, `metadata` with `file`, `page`, `doc_type`, …):

```powershell
uv run python -c "import json,collections as c; r=[json.loads(l) for l in open('data/vectorstore/chunks.jsonl',encoding='utf-8')]; print(len(r)); print(c.Counter(x['metadata']['file'] for x in r).most_common())"
```

Re-run it after every ingest; the numbers change with the chunker version.
