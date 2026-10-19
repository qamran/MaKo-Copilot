import pytest
from langchain_openai import ChatOpenAI
from langchain_typesafe import TypeSafeClassifier

from src import llm
from src.config import Settings


@pytest.fixture
def settings(api_key_env, monkeypatch):
    monkeypatch.setenv("HELPER_MODEL", "openai/helper-x")
    monkeypatch.setenv("ANSWER_MODEL", "openai/answer-y")
    return Settings(_env_file=None)


def test_answer_model_points_at_openrouter(settings):
    m = llm.get_chat_model("answer", settings)
    assert isinstance(m, ChatOpenAI)
    assert m.model_name == "openai/answer-y"
    assert m.openai_api_base == "https://openrouter.ai/api/v1"
    assert m.openai_api_key.get_secret_value() == "test-key"


def test_helper_role_uses_helper_model(settings):
    assert llm.get_chat_model("helper", settings).model_name == "openai/helper-x"


def test_unknown_role_is_rejected(settings):
    with pytest.raises(ValueError, match="role"):
        llm.get_chat_model("writer", settings)


def test_decision_model_is_jev_via_openrouter(settings):
    clf = llm.get_decision_model(settings)
    assert isinstance(clf, TypeSafeClassifier)
    assert clf.model == "typesafe/jev-1.13"
    assert clf.base_url == "https://openrouter.ai/api"


def test_helper_fails_fast_so_fail_soft_steps_do_not_stall(settings):
    """Review finding: a stalled helper blocked a search for ~3 minutes (60 s x 3 tries)."""
    helper = llm.get_chat_model("helper", settings)
    assert helper.request_timeout <= 20
    assert helper.max_retries <= 1


def test_decision_model_does_not_print_the_beta_warning():
    """A fresh process: langchain warns once per process, so an in-process check depends on test order."""
    import os
    import subprocess
    import sys

    env = {**os.environ, "OPENROUTER_API_KEY": "test-key"}
    run = subprocess.run(
        [sys.executable, "-W", "always", "-c", "from src import llm; llm.get_decision_model()"],
        capture_output=True, text=True, env=env, timeout=60,
    )
    assert run.returncode == 0, run.stderr
    assert "beta" not in run.stderr.lower()


def test_answer_model_can_be_overridden_per_call(settings):
    assert llm.get_chat_model("answer", settings, model="anthropic/claude-haiku-4.5").model_name == "anthropic/claude-haiku-4.5"
    assert llm.get_chat_model("answer", settings).model_name == "openai/answer-y"


def test_helper_model_cannot_be_overridden(settings):
    with pytest.raises(ValueError, match="answer"):
        llm.get_chat_model("helper", settings, model="anthropic/claude-haiku-4.5")


def test_the_helper_never_streams_so_its_usage_is_reported(api_key_env):
    """Live 2026-10-19: inside the agent, LangGraph streams every chat model; the rewriter's streamed json_schema
    call ended without usage, so its tokens were missing from the cost and the prompt inspector."""
    from src.llm import get_chat_model

    assert get_chat_model("helper").disable_streaming is True
    assert get_chat_model("answer").disable_streaming is False  # the answer streams to the chat
