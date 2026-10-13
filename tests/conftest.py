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
