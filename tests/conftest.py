import pytest

from src.config import get_settings


@pytest.fixture
def api_key_env(monkeypatch):
    """A fake OpenRouter key so Settings() validates without the real .env."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
