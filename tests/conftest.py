import pytest

from src.config import get_settings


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
