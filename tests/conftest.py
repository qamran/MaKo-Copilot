import pytest

from src.config import get_settings

MODEL_HOSTS = ("openrouter.ai", "api.openai.com", "api.anthropic.com")


@pytest.fixture(autouse=True)
def no_model_network(request, monkeypatch):
    """Sprint 1 review (#57): a forgotten mock must fail the test, not bill a request. Offline tests may not reach a
    model provider; the call raises, and the test fails at teardown even if a client library swallowed the exception
    (the openai client wraps it into a connection error and retries)."""
    calls: list[str] = []
    if request.node.get_closest_marker("live"):
        yield calls
        return
    import httpx

    def blocked(req) -> bool:
        host = req.url.host
        return any(host == h or host.endswith("." + h) for h in MODEL_HOSTS)

    def refuse(req):
        calls.append(f"{req.method} {req.url.host}{req.url.path}")
        raise RuntimeError(f"unmocked network call in an offline test: {req.method} {req.url.host}{req.url.path}")

    import httpx2  # langchain_typesafe (Jev) uses this separate stack (final review 7.10)

    def guard(module) -> None:
        sync_send, async_send = module.HTTPTransport.handle_request, module.AsyncHTTPTransport.handle_async_request

        def handle(self, req):
            return refuse(req) if blocked(req) else sync_send(self, req)

        async def handle_async(self, req):
            return refuse(req) if blocked(req) else await async_send(self, req)

        monkeypatch.setattr(module.HTTPTransport, "handle_request", handle)
        monkeypatch.setattr(module.AsyncHTTPTransport, "handle_async_request", handle_async)

    guard(httpx)
    guard(httpx2)
    yield calls
    if calls:
        pytest.fail(f"unmocked network call(s) in an offline test: {calls}")


@pytest.fixture
def api_key_env(monkeypatch):
    """A fake OpenRouter key so Settings() validates without the real .env."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


from pathlib import Path

from tests.fakes import KeywordEmbeddings


@pytest.fixture
def make_store(tmp_path):
    from src.rag.store import open_store

    def factory(name: str = "kb"):
        return open_store(embeddings=KeywordEmbeddings(), persist_dir=Path(tmp_path) / name)

    return factory


@pytest.fixture
def make_corpus(make_store):
    """A Chroma store and a BM25 index over the same small set of chunks."""
    from langchain_core.documents import Document

    from src.rag.bm25 import BM25Index

    def factory(*items: tuple[str, dict]):
        records = []
        for i, (text, metadata) in enumerate(items):
            cid = f"c:{i:05d}"
            records.append({"id": cid, "text": text, "metadata": {**metadata, "chunk_id": cid}})
        kb = make_store()
        kb.add_documents([Document(page_content=r["text"], metadata=r["metadata"]) for r in records], ids=[r["id"] for r in records])
        return kb, BM25Index(records)

    return factory
