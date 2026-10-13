import pytest


@pytest.fixture
def api_key_env(monkeypatch):
    """A fake OpenRouter key so Settings() validates without the real .env."""
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    yield
