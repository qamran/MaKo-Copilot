# What's inside the vector store

Everything under `data/vectorstore/`, explained from the top down. Measured read-only on 2026-10-22 (chunker v7, 6,294 chunks). The folder is gitignored and built by the ingest (`uv run python -m src.rag.ingest`); numbers change with every re-ingest.

```
data/vectorstore/                         330 MB, gitignored, built by the ingest
├── chroma/                               the vector database (Chroma)
│   ├── chroma.sqlite3                    132 MB  texts, metadata, bookkeeping
│   ├── 900655bf-…/                       ~102 MB  search index for the e5 collection
│   │   ├── data_level0.bin
│   │   ├── header.bin
│   │   ├── index_metadata.pickle
│   │   ├── length.bin
│   │   └── link_lists.bin
│   └── 13377875-…/                       ~96 MB   search index for the Qwen collection
│       └── (same five files)
├── chunks.jsonl                          8 MB    all chunks as plain text, for keyword search
└── index_state.json                      2 KB    the ingest's record of what it has processed
```

## The big picture

The ingest turned the 12 source PDFs into **6,294 chunks**: short passages of about 800 characters. Each chunk is stored **three ways**, because the app searches in two ways:

| Stored as | Where | Used for |
|---|---|---|
| a **vector** (a list of numbers capturing its meaning) | `chroma/` | **meaning search**: "find passages that mean something like the question" |
| plain **text** | `chunks.jsonl` | **keyword search (BM25)**: "find passages containing *Z29*" |
| a **fingerprint** of its source PDF | `index_state.json` | skipping unchanged documents when the ingest runs again |

---

## Why Chroma

Chroma was fixed in the stack at the start (`CLAUDE.md` › Stack; dev-plan › Decisions › Vector store: "simple and supports metadata filtering"). The reasons below are what that one line stands for, as the project later relied on them.

| Reason | Where it shows |
|---|---|
| **Local, no server.** The store is a folder on disk; `uv sync` plus the ingest is the whole setup, also for a grader on a fresh clone. | `src/rag/store.py` opens a `Chroma(persist_directory=…)` |
| **The licence requires it (D0).** The EDI@Energy text must stay on this machine; a cloud vector database would mean uploading it. | dev-plan › Decisions › EDI@Energy licence |
| **Metadata filters.** `search_kb`'s `message_type`, `doc_type` and `format_version` (D4) become Chroma's `where` filter directly; the ingest deletes a document's chunks with the same filter. | `Filters.where()` → `similarity_search_with_score(…, filter=where)` in `src/rag/retriever.py`; `kb.get(where={"file": …})` in `src/rag/store.py` |
| **LangChain integration.** `langchain-chroma` is a ready LangChain vector store, and the course stack is LangChain. | `pyproject.toml`: `chromadb`, `langchain-chroma` |
| **One collection per embedding model.** The Qwen switch (6.7) kept e5 as a fallback without mixing 768- and 4,096-number vectors. | `collection_name(model)` in `src/rag/store.py` |
| **Enough for the size.** 6,294 chunks is small for Chroma. Measured in one traced search (2026-10-22): a Chroma lookup takes 14–42 ms once the index is open (0.83 s for the first one); the search's 28.4 s went almost entirely to model calls, mostly embedding the 4 queries via OpenRouter (21.0 s). | [tool calling](tools-calling.md) › `search_kb` › worked example |

**What it cost:**
- **No keyword search we use.** Chroma's built-in full-text index isn't BM25, so keyword search runs separately over `chunks.jsonl` (`src/rag/bm25.py`), and every chunk is stored twice.
- **330 MB on disk**, mostly the HNSW index files of two collections.
- **Opaque files.** The data sits in SQLite and binary index files (one a pickle), harder to inspect than plain text.
- **A shared ingest record.** `index_state.json` is ours, not Chroma's, and is shared by both collections (see below).

**Alternatives, never formally compared at the time:**

| Option | Why not here |
|---|---|
| FAISS | fast and local, but a search index rather than a database: metadata filtering in LangChain's wrapper is applied in Python around the search, and texts and metadata are kept in a separate pickled docstore |
| Qdrant | strong filtering and an embedded local mode, but a less common choice in the course material; its strengths (scale, a server) aren't needed for 6,294 chunks |
| pgvector | needs a running PostgreSQL server: too much setup for a course project a grader must run |
| Pinecone (or another hosted store) | cloud only, so the licensed text would leave the machine (conflicts with D0) |

For a commercial version with several users, a server-based store (Qdrant or pgvector) would be worth revisiting, together with BM25 inside the same store.

---

## `chroma/`: the vector database

Chroma is the database library the app uses for vectors (`src/rag/store.py`). It keeps **two collections**: the same 6,294 chunks, embedded by two different models.

| Collection | Embedding model | Vector size | Index folder | Used |
|---|---|---|---|---|
| `mako_kb__qwen-qwen3-embedding-8b` | Qwen3 via OpenRouter | **4,096** numbers per chunk | `13377875-…` | **by the app** |
| `mako_kb` | local multilingual-e5 | **768** numbers per chunk | `900655bf-…` | the fallback (`EMBEDDING_MODEL`) |

The folder names are Chroma's internal IDs, so you can't tell them apart by name; the mapping above comes from Chroma's own `segments` table.

### `chroma.sqlite3`: the main database (132 MB)

An ordinary SQLite database holding everything **except** the fast search index. The main tables:

| Table | Rows | What it holds |
|---|---:|---|
| `collections` | 2 | the two collections, their names and vector sizes |
| `segments` | 4 | per collection one "vector" part (the index folder) and one "metadata" part (this database) |
| `embeddings` | 12,588 | one row per chunk per collection (6,294 × 2), with its ID, e.g. `gpke-teil2.pdf:00042` |
| `embedding_metadata` | 128,696 | the chunk's **text** plus its labels, as key/value rows: `file`, `title`, `section`, `page`, `doc_type`, `message_type`, `format_version`, `valid_from`, `source_url`, `chunk_id` |
| `embedding_fulltext_search` (+ helper tables) | 12,588 | Chroma's own built-in text index; the app does not use it (its keyword search is BM25 over `chunks.jsonl`) |
| `embeddings_queue` | 984 | Chroma's write log: recently added vectors not yet merged into an index folder; Chroma applies them automatically when it opens the store |
| `migrations`, `tenants`, `databases`, `max_seq_id`, … | | Chroma's internal housekeeping |

**The metadata filters work here.** When the agent sets `message_type = APERAK` or `doc_type = ahb`, Chroma narrows the search with these labels.

### The two index folders: the fast search part

Comparing a question's vector with all 6,294 chunk vectors one by one would be slow. Chroma builds an **HNSW index** (*Hierarchical Navigable Small World*): a road map linking each vector to its nearest neighbours, so a search jumps towards the closest passages in a few steps.

| File | What it holds |
|---|---|
| `data_level0.bin` | the bulk (~96–101 MB): every vector plus its links to neighbouring vectors on the map's base layer |
| `link_lists.bin` | the links on the upper "express" layers of the map, used to reach the right area quickly |
| `length.bin` | small per-entry bookkeeping of the index |
| `header.bin` | the index's settings (vector size, distance measure, capacity) |
| `index_metadata.pickle` | which chunk ID sits at which position in the index, stored as a pickled Python object |

Both folders are about the same size although Qwen vectors are five times longer than e5's: HNSW reserves space in advance, and each folder was written at a different point in its life (some Qwen vectors still wait in `embeddings_queue`). File size here is not a direct measure of content.

---

## `chunks.jsonl`: the chunks as plain text (8 MB)

One line per chunk, in JSON:

```json
{"id": "aperak-ahb-1-1.pdf:00000",
 "text": "APERAK AHB 1.1 › APERAK Anwendungshandbuch\n\nVersion: 1.1 …",
 "metadata": {"file": "aperak-ahb-1-1.pdf", "page": 1, "doc_type": "ahb", "message_type": "APERAK", …}}
```

- **The BM25 keyword search reads it** (`src/rag/bm25.py`). BM25 finds exact codes like `Z29` or `55001` that meaning search can miss: the "hybrid" in hybrid search.
- Every text starts with its **heading path** ("APERAK AHB 1.1 › APERAK Anwendungshandbuch"). It helps both searches, and tells the model where a passage comes from.
- It is the source of the statistics in [embedding benchmarks](embedding-benchmarks.md), and the easiest file to inspect, unlike the binary Chroma files.

## `index_state.json`: the ingest's record (2 KB)

One entry per PDF (12 entries):

```json
"gpke-teil1.pdf": {"pdf": "2f5ddde0…", "fingerprint": "3f2aaed3…"}
```

- `pdf`: a hash of the PDF file itself.
- `fingerprint`: a hash of **the PDF + its manifest entry + the chunker version + the embedding model**.

When the ingest runs again, a document with an unchanged fingerprint is **skipped**. Change any of the four (a new PDF, edited metadata, a new chunker, another embedding model) and only that document is processed again. The file is saved after every document, so an interrupted ingest resumes where it stopped.

The known catch: this one file is **shared by both collections**, so switching the embedding model back to e5 re-embeds everything, even though the e5 collection is still there (dev-plan › Deferred review findings, 6.7).

---

## Practical notes

- **Never edit these files by hand.** Only the ingest writes them.
- **Deleting the whole folder is safe**, but rebuilding takes about an hour and costs embedding calls. Run the ingest detached and on its own (dev-plan › Risks).
- **It stays out of git:** `chroma.sqlite3` and `chunks.jsonl` contain the licensed EDI@Energy text (dev-plan D0).
- **It is 330 MB because both collections are kept.** Dropping the e5 fallback collection would free roughly a third, at the price of no offline fallback.
- **Two files are pickles** (`index_metadata.pickle` here, and the judge cache in `data/eval_cache/`): only ever open pickle files you created yourself.

Related: [embedding benchmarks](embedding-benchmarks.md) (the KB in numbers), [embedding-model decision](embedding-model-decision.md) (why Qwen), [how to handle future updates](how-to-handle-future-updates.md) (§5, a new embedding model).
