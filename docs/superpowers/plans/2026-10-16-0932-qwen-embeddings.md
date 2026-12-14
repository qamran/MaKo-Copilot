# 6.7 Embeddings via OpenRouter (Qwen): Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace local `intfloat/multilingual-e5-base` with `qwen/qwen3-embedding-8b` via OpenRouter. Licensed passages may only reach zero-data-retention providers. The e5 model then no longer loads in the app, the ingest or the evaluation, which ends the low-memory kills.

**Architecture:**
- **`src/rag/embeddings.py`** gets `OpenRouterEmbeddings`. It is a LangChain `Embeddings` built on the `openai` client (already a dependency, so we control the batching, the prefixes and the provider routing), plus a `make_embeddings(settings)` factory.
- **`src/rag/store.py`** opens one Chroma collection per embedding model, because vector sizes differ (768 vs 4,096). e5 keeps `mako_kb`.
- **`src/rag/ingest.py`** fingerprints the embedding model, so a switch re-indexes.
- **`src/rag/retriever.py`** falls back to BM25 when the embedding call fails.
- **`eval/score.py`** uses the factory for answer relevancy.

**Tech Stack:** as before; no new dependencies. `sentence-transformers` stays, for the e5 rollback path and the chunker's tokenizer.

**Spec:** issues #52, #53, #54; [`docs/embedding-model-decision.md`](../../embedding-model-decision.md); [`docs/research/2026-10-16-0909-openrouter-embeddings.md`](../../research/2026-10-16-0909-openrouter-embeddings.md); the user's D0 revision of 2026-10-16: licensed passages may be embedded via OpenRouter, **zero-data-retention providers only**.

## Global Constraints

- **Commits:** every commit references its issue. The finishing commit of each issue ends with `Closes #N`. Push both repos after each task.
- **Provider pinning (verified 2026-10-16 via `/models/qwen/qwen3-embedding-8b/endpoints` and `/endpoints/zdr`):** Qwen 8B is served by Nebius (`nebius`, $0.01), DeepInfra (`deepinfra/us`, $0.01) and SiliconFlow (`siliconflow/fp8`, $0.04, fp8-quantized). All three are on the ZDR list.
  - Pin `order: ["nebius", "deepinfra"]`, `allow_fallbacks: false` and `data_collection: "deny"`. Leave SiliconFlow out, so passages and questions come from the same unquantized weights.
  - Accept a response only if its `provider` is Nebius or DeepInfra; otherwise raise (fail closed).
- **Query prefix:** `Instruct: Given a question about German energy-market communication, retrieve passages that answer it\nQuery:{text}`. Documents get no prefix (Qwen model card).
- **Collections:** the name is `mako_kb` for `intfloat/multilingual-e5-base`, and `mako_kb__<model id with every character outside [A-Za-z0-9._-] replaced by "-">` for any other model.
- **Heavy jobs** (ingest, retrieval check, collect, live tests) run as detached processes with a log, one at a time (dev-plan › Risks › Low memory).
- **Licence:** dev-plan D0 and D1 rows are rewritten in Task 5, with the date and "user decision".

## Review Focus

1. **A provider outside the pin answers anyway** (OpenRouter routing changes). Expected: raise, and embed nothing into the store. Pinned in Task 3.
2. **OpenRouter down or the key out of credit during a search.** Expected: the answer still comes from BM25 hits, with a visible note in the RAG steps; no crash. Pinned in Task 4.
3. **OpenRouter fails halfway through the ingest.** Expected: files finished before the error keep their state, and a re-run continues. Covered by the existing per-file state save; asserted in Task 2.
4. **Switching back to e5.** Expected: the fingerprint differs, so the files re-index into `mako_kb`. Pinned in Task 2.
5. **An empty string or an empty list to embed.** Expected: no API call; `[]` for an empty list. Pinned in Task 3.

---

### Task 1: Baseline: finish 6.6 on e5 (#51)

The 6.6 measurement is still open. Running it on e5 first gives the baseline Qwen is compared against, and keeps the two changes apart.

- [ ] Retrieval check (detached, log): `uv run python -m eval.check_retrieval "By when must the previous metering point operator send its device takeover offer (Geräteübernahmeangebot)?"`, then with no arguments. Expected: `wim-teil1.pdf:00143` in the pool; `00061` and `00043` first.
- [ ] Live tests (detached, log): `uv run pytest -m live -q`. Expected: 51 passed.
- [ ] RAGAs: `uv run python -m eval.collect` (detached), then `uv run --project eval python -m eval.score --run eval/runs/<id>`.
- [ ] Docs per the 6.6 plan, Task 3: a new column in `docs/evaluation.md`, the README row, and dev-plan (tick 6.6, Decisions). Commit with `Closes #51`.

### Task 2: The fingerprint includes the embedding model (#52)

**Files:** Modify `src/rag/ingest.py` (`state_entry`, `ingest`, `main`). Test `tests/test_ingest.py`.

- [ ] **Failing tests** (append; `run`, `setup_raw` and `doc` exist in the module, and `run` must pass `embedding_model` through, so extend it to `run(tmp_path, kb, docs, raw, embedding_model="m1")` if it doesn't accept it):

```python
def test_embedding_model_change_reindexes_and_same_model_skips(tmp_path, make_store):
    kb = make_store()
    raw = setup_raw(tmp_path, {"a.pdf": "# A\nMaLo"})
    run(tmp_path, kb, [doc("a.pdf")], raw, embedding_model="intfloat/multilingual-e5-base")

    assert run(tmp_path, kb, [doc("a.pdf")], raw, embedding_model="intfloat/multilingual-e5-base").skipped_files == ["a.pdf"]
    assert run(tmp_path, kb, [doc("a.pdf")], raw, embedding_model="qwen/qwen3-embedding-8b").added_files == ["a.pdf"]
    assert run(tmp_path, kb, [doc("a.pdf")], raw, embedding_model="intfloat/multilingual-e5-base").added_files == ["a.pdf"]
```

- [ ] Run it. Expected: FAIL (`ingest()` has no `embedding_model` parameter).
- [ ] **Implement:**
  - `state_entry(doc, path, embedding_model: str = "")`: fingerprint over `f"{pdf}|{doc.model_dump_json()}|{CHUNKER_VERSION}|{embedding_model}"`.
  - `ingest(..., embedding_model: str = "")` passes it through.
  - `main()` passes `settings.embedding_model`.
  - The model has never been part of the hash, so today's e5 index re-indexes once after this change. That is intended; Task 6 re-ingests anyway.
- [ ] Run `uv run pytest -q`. Expected: all pass. Commit `fix(rag): the ingest fingerprint includes the embedding model (#52)` with `Closes #52`. Push.

### Task 3: `OpenRouterEmbeddings` and the factory (#53)

**Files:** Modify `src/rag/embeddings.py` and `src/rag/store.py`. Test `tests/test_embeddings.py` and `tests/test_store.py` (create if missing).

**Interfaces:**
- `OpenRouterEmbeddings(model: str, api_key: str, client=None, batch: int = 64)`. `client` is an `openai.OpenAI`-shaped object (tests pass a fake with `.embeddings.create(**kwargs)`).
- `make_embeddings(settings) -> Embeddings`: e5 for ids starting `intfloat/`, OpenRouter otherwise.
- `collection_name(model: str) -> str`.
- `ALLOWED_PROVIDERS = ("Nebius", "DeepInfra")`; `PROVIDER_ROUTING = {"order": ["nebius", "deepinfra"], "allow_fallbacks": False, "data_collection": "deny"}`.

- [ ] **Failing tests** (`tests/test_embeddings.py`):

```python
from types import SimpleNamespace

import pytest

from src.rag.embeddings import ALLOWED_PROVIDERS, QWEN_QUERY, OpenRouterEmbeddings, PROVIDER_ROUTING


class FakeEmbeddingsAPI:
    def __init__(self, provider="Nebius"):
        self.calls, self.provider = [], provider

    def create(self, **kwargs):
        self.calls.append(kwargs)
        data = [SimpleNamespace(index=i, embedding=[float(i), 1.0]) for i, _ in enumerate(kwargs["input"])]
        return SimpleNamespace(data=list(reversed(data)), model_extra={"provider": self.provider})


def fake_client(provider="Nebius"):
    return SimpleNamespace(embeddings=FakeEmbeddingsAPI(provider))


def test_documents_are_batched_unprefixed_and_pinned_to_zero_retention_providers():
    client = fake_client()
    emb = OpenRouterEmbeddings("qwen/qwen3-embedding-8b", api_key="k", client=client, batch=2)

    vectors = emb.embed_documents(["a", "b", "c"])

    assert [c["input"] for c in client.embeddings.calls] == [["a", "b"], ["c"]]
    assert all(c["extra_body"] == {"provider": PROVIDER_ROUTING} for c in client.embeddings.calls)
    assert all(c["model"] == "qwen/qwen3-embedding-8b" for c in client.embeddings.calls)
    assert vectors == [[0.0, 1.0], [1.0, 1.0], [0.0, 1.0]]  # reordered by index


def test_queries_get_the_qwen_instruction():
    client = fake_client()
    OpenRouterEmbeddings("qwen/qwen3-embedding-8b", api_key="k", client=client).embed_query("Frist?")
    assert client.embeddings.calls[0]["input"] == [QWEN_QUERY.format(query="Frist?")]


def test_a_response_from_another_provider_fails_closed():
    emb = OpenRouterEmbeddings("qwen/qwen3-embedding-8b", api_key="k", client=fake_client("SiliconFlow"))
    with pytest.raises(RuntimeError, match="SiliconFlow"):
        emb.embed_documents(["licensed text"])


def test_empty_input_makes_no_call():
    client = fake_client()
    assert OpenRouterEmbeddings("qwen/qwen3-embedding-8b", api_key="k", client=client).embed_documents([]) == []
    assert client.embeddings.calls == []


def test_allowed_providers_match_the_routing_pin():
    assert [p.lower() for p in ALLOWED_PROVIDERS] == PROVIDER_ROUTING["order"]
```

`tests/test_store.py`:

```python
from src.rag.store import collection_name


def test_e5_keeps_its_collection_and_other_models_get_their_own():
    assert collection_name("intfloat/multilingual-e5-base") == "mako_kb"
    assert collection_name("qwen/qwen3-embedding-8b") == "mako_kb__qwen-qwen3-embedding-8b"


def test_factory_picks_the_backend_by_model_id(monkeypatch):
    from src.rag import embeddings

    s = type("S", (), {"embedding_model": "qwen/qwen3-embedding-8b",
                       "openrouter_api_key": type("K", (), {"get_secret_value": lambda self: "k"})()})()
    assert isinstance(embeddings.make_embeddings(s), embeddings.OpenRouterEmbeddings)
    monkeypatch.setattr(embeddings, "E5Embeddings", lambda name: ("e5", name))
    s.embedding_model = "intfloat/multilingual-e5-base"
    assert embeddings.make_embeddings(s) == ("e5", "intfloat/multilingual-e5-base")
```

- [ ] Run them. Expected: ImportError.
- [ ] **Implement** in `src/rag/embeddings.py`:

```python
QWEN_QUERY = "Instruct: Given a question about German energy-market communication, retrieve passages that answer it\nQuery:{query}"
# Zero data retention only (D0, revised 2026-10-16). SiliconFlow also serves Qwen 8B with ZDR, but fp8-quantized:
# documents and queries must come from the same weights, so it is left out.
PROVIDER_ROUTING = {"order": ["nebius", "deepinfra"], "allow_fallbacks": False, "data_collection": "deny"}
ALLOWED_PROVIDERS = ("Nebius", "DeepInfra")


class OpenRouterEmbeddings(Embeddings):
    """Embeddings through OpenRouter's OpenAI-compatible /embeddings endpoint, pinned to zero-retention providers."""

    def __init__(self, model: str, api_key: str, client=None, batch: int = 64):
        if client is None:
            from openai import OpenAI

            client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=api_key, max_retries=3, timeout=60)
        self.model, self._client, self._batch = model, client, batch

    def _embed(self, texts: list[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for i in range(0, len(texts), self._batch):
            response = self._client.embeddings.create(
                model=self.model, input=texts[i : i + self._batch], extra_body={"provider": PROVIDER_ROUTING}
            )
            provider = (getattr(response, "model_extra", None) or {}).get("provider")
            if provider not in ALLOWED_PROVIDERS:
                raise RuntimeError(f"embedding served by {provider!r}, not a pinned zero-retention provider")
            vectors.extend(item.embedding for item in sorted(response.data, key=lambda item: item.index))
        return vectors

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(list(texts))

    def embed_query(self, text: str) -> list[float]:
        return self._embed([QWEN_QUERY.format(query=text)])[0]


def make_embeddings(settings) -> Embeddings:
    if settings.embedding_model.startswith("intfloat/"):
        return E5Embeddings(settings.embedding_model)
    return OpenRouterEmbeddings(settings.embedding_model, settings.openrouter_api_key.get_secret_value())
```

  In `src/rag/store.py`:
  - Add `collection_name(model)`. For e5 it returns `"mako_kb"`; otherwise `"mako_kb__" + re.sub(r"[^A-Za-z0-9._-]", "-", model)`.
  - `open_store` uses `make_embeddings(s)` and `collection_name(s.embedding_model)`. When the caller passes its own `embeddings` (tests), keep `COLLECTION`.
- [ ] Run the suite. Commit `feat(rag): OpenRouter embeddings pinned to zero-retention providers; one collection per model (#53)`. Push.

### Task 4: Search falls back to BM25 when the embedding call fails (#53)

**Files:** Modify `src/rag/retriever.py` (`_fused`, `RetrievalSteps`) and `app.py` (`render_rag_steps`). Test `tests/test_retriever.py` and `tests/test_app.py`.

- [ ] **Failing test:**

```python
class FailingStore(RankedStore):
    def similarity_search_with_score(self, query, k, filter=None):
        raise ConnectionError("Unable to reach OpenRouter.")


def test_embedding_failure_falls_back_to_bm25_and_is_recorded(make_corpus):
    _, bm25 = make_corpus(("APERAK Fehlercode Z29 Angabe fehlt", {}))
    result = search("Z29", FailingStore({}), bm25, Filters(), PLAIN)
    assert [c.text for c in result.chunks] == ["APERAK Fehlercode Z29 Angabe fehlt"]
    assert "OpenRouter" in result.steps.vector_error
```

- [ ] **Implement:**
  - Add `vector_error: str | None = None` to `RetrievalSteps`.
  - In `_fused`, wrap the `vector_hits(...)` call: `except Exception as error: steps.vector_error = describe_error(error); found = []`.
  - Once a query has failed, skip the vector call for the remaining queries; one failed call is enough evidence.
  - In `app.py`, add `("vector search", s.vector_error)` to the "⚠️ … skipped" loop.
  - Add a matching app test in the style of `test_grading_failure_is_shown_in_rag_steps`: monkeypatch the store's `similarity_search_with_score` to raise, and assert "vector search skipped" in the steps.
- [ ] Run the suite. Commit `feat(rag): search falls back to BM25 when the embedding call fails (#53)`. Push.

### Task 5: Default model, eval, config and docs (#53)

**Files:** `src/config.py`, `.env.example`, `eval/score.py`, `README.md`, `dev-plan.md`, `tests/test_config.py`, `tests/live/test_openrouter_embeddings.py` (new).

- [ ] `tests/test_config.py`: the default `embedding_model` is `"qwen/qwen3-embedding-8b"` (fails first).
- [ ] Set the default in `src/config.py`; `.env.example`: `# EMBEDDING_MODEL=qwen/qwen3-embedding-8b`, with a comment that `intfloat/multilingual-e5-base` is the local fallback.
- [ ] `eval/score.py`: rename `E5RagasEmbeddings` to `QueryRagasEmbeddings`, wrapping any LangChain `Embeddings` and calling `embed_query` on both sides. Build it from `make_embeddings(s)`.
- [ ] Live test `tests/live/test_openrouter_embeddings.py` (`pytest.mark.live`):
  - one query and two short synthetic sentences (as in `test_e5.py`), never KB text;
  - assert 4,096 dimensions;
  - assert related > unrelated cosine;
  - assert the provider check passed (no exception).
- [ ] README: in the Models table, the embedding row becomes Qwen via OpenRouter (ZDR-pinned), with e5 as the local fallback. `test_readme_settings_match_the_config_defaults` needs the new default in the README. Update the ingest text and "Memory" known limitation.
- [ ] dev-plan: rewrite the D0 row (licensed passages may be embedded via OpenRouter through the pinned zero-retention providers, user decision 2026-10-16) and the D1 row (Qwen via OpenRouter; e5 kept as fallback), and link `docs/embedding-model-decision.md`.
- [ ] Run the suite; run `uv run pytest -m live tests/live/test_openrouter_embeddings.py -q`. Commit with `Closes #53`. Push.

### Task 6: Re-ingest, calibrate, measure (#54)

- [ ] Re-ingest (detached: `Start-Process uv -ArgumentList run,python,-m,src.rag.ingest -RedirectStandardOutput <log> -PassThru`), then watch the PID. Expected: 12 files, about 6,294 chunks into `mako_kb__qwen-qwen3-embedding-8b`; OpenRouter cost about $0.03 (the activity view shows it).
- [ ] **Calibrate the noise floor:**
  - Write a scratch script (not committed) that embeds the 15 golden questions plus 5 off-topic questions ("Wie backe ich Brot?", "What is the capital of France?", …).
  - Record the top-1 cosine for each against the store.
  - Set `retrieval_min_score` just below the lowest on-topic top-1 score, but only if that clearly separates from off-topic. Otherwise set it to a low floor (e.g. 0.3) and leave relevance to Jev.
  - Record the numbers in Decisions › "Retrieval thresholds", and update the comment in `src/config.py`.
- [ ] Retrieval check on the three key questions; live tests (detached). Expected: 51 + 1 passed.
- [ ] RAGAs, one try, against the Task 1 baseline. Success: recall 1.00, precision ≥ baseline, faithfulness ≥ baseline − 0.02. If missed: document, and ask the user whether to keep Qwen or roll back (set `EMBEDDING_MODEL` back to e5; the fingerprint re-indexes).
- [ ] Docs:
  - `docs/evaluation.md`: a new column and section;
  - README: results row, memory note;
  - `docs/reflection.md`: an embedding section;
  - `docs/embedding-model-decision.md`: status "switched (2026-10-xx)" plus the measured outcome;
  - dev-plan: tick 6.7, Risks › Low memory "resolved by …", status line, Next steps.
- [ ] Final whole-branch review (fresh reviewer, most capable model). Fix Important findings test-first. Commit with `Closes #54`. Push.
