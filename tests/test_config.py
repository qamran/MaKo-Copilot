from pathlib import Path

import pytest
from pydantic import ValidationError

from src.config import PROJECT_ROOT, Settings


def test_defaults(api_key_env):
    s = Settings(_env_file=None)
    assert s.openrouter_api_key.get_secret_value() == "test-key"
    assert s.helper_model == "openai/gpt-6-luna"
    assert s.answer_model == "openai/gpt-6-luna"
    assert s.decision_model == "typesafe/jev-1.13"
    assert s.embedding_model == "qwen/qwen3-embedding-8b"  # via OpenRouter (6.7); e5 stays the local fallback
    assert s.raw_dir == PROJECT_ROOT / "data" / "raw"
    assert s.vectorstore_dir == PROJECT_ROOT / "data" / "vectorstore"
    assert s.retrieval_k == 6
    assert 0.0 <= s.retrieval_min_score < 1.0


def test_env_overrides_model(api_key_env, monkeypatch):
    monkeypatch.setenv("ANSWER_MODEL", "anthropic/claude-sonnet-5.5")
    assert Settings(_env_file=None).answer_model == "anthropic/claude-sonnet-5.5"


def test_missing_key_names_the_variable(monkeypatch):
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    with pytest.raises(ValidationError, match="openrouter_api_key"):
        Settings(_env_file=None)


def test_key_is_masked_in_repr(api_key_env):
    assert "test-key" not in repr(Settings(_env_file=None))


def test_blank_key_is_rejected(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "   ")
    with pytest.raises(ValidationError, match="openrouter_api_key"):
        Settings(_env_file=None)


def test_min_grade_default(api_key_env):
    assert Settings(_env_file=None).retrieval_min_grade == 0.9


def test_env_file_is_anchored_at_the_project_root():
    assert (PROJECT_ROOT / "pyproject.toml").exists()
    assert Path(Settings.model_config["env_file"]) == PROJECT_ROOT / ".env"


def test_answer_model_choices_put_the_configured_model_first_once(api_key_env, monkeypatch):
    from src.config import ANSWER_MODELS, answer_model_choices

    monkeypatch.setenv("ANSWER_MODEL", "anthropic/claude-sonnet-5.5")
    choices = answer_model_choices(Settings(_env_file=None))
    assert choices[0] == "anthropic/claude-sonnet-5.5"
    assert sorted(choices) == sorted(set(ANSWER_MODELS))


def test_env_example_lines_are_safe_to_uncomment():
    """Final review 6.7: a note after the value became part of EMBEDDING_MODEL when the line was uncommented."""
    for line in (PROJECT_ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        stripped = line.lstrip("# ")
        if "=" in stripped and stripped.split("=", 1)[0].isupper():
            value = stripped.split("=", 1)[1]
            assert " " not in value.strip(), line


def test_fallback_order_names_another_model_and_never_itself(api_key_env):
    """#55 (Sprint 1 review): a named fallback answer model, never the failing model again."""
    from src.config import answer_models_with_fallback

    s = Settings(_env_file=None)
    assert s.answer_fallback_model == "anthropic/claude-haiku-4.5"
    assert answer_models_with_fallback(s, "openai/gpt-6-luna") == ["openai/gpt-6-luna", "anthropic/claude-haiku-4.5"]
    assert answer_models_with_fallback(s, "anthropic/claude-haiku-4.5") == ["anthropic/claude-haiku-4.5", "openai/gpt-6-luna"]
    same = Settings(_env_file=None, answer_fallback_model="openai/gpt-6-luna")
    assert answer_models_with_fallback(same, "openai/gpt-6-luna") == ["openai/gpt-6-luna"]
