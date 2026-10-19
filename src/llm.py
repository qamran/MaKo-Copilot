"""Model clients. Every call goes through OpenRouter (course requirement)."""

import warnings
from typing import Literal

from langchain_core._api import LangChainBetaWarning
from langchain_openai import ChatOpenAI
from langchain_typesafe import TypeSafeClassifier

from src.config import Settings, get_settings

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
# langchain-typesafe appends /v1/systemone itself.
OPENROUTER_DECISIONS_BASE_URL = "https://openrouter.ai/api"

Role = Literal["helper", "answer"]


def get_chat_model(role: Role, settings: Settings | None = None, model: str | None = None) -> ChatOpenAI:
    """model overrides the answer model (sidebar switcher); the helper stays fixed."""
    s = settings or get_settings()
    if model and role != "answer":
        raise ValueError("only the answer model can be overridden")
    models = {"helper": s.helper_model, "answer": model or s.answer_model}
    if role not in models:
        raise ValueError(f"unknown role {role!r}; expected 'helper' or 'answer'")
    return ChatOpenAI(
        model=models[role],
        api_key=s.openrouter_api_key,
        base_url=OPENROUTER_BASE_URL,
        temperature=0.2,
        # The helper only runs fail-soft retrieval steps: give up quickly instead of stalling the search.
        timeout=20 if role == "helper" else 60,
        max_retries=1 if role == "helper" else 2,
        stream_usage=True,
        # Nothing shows the helper's output token by token, and inside the agent a streamed structured-output call
        # ends without usage: one complete response keeps its tokens in the cost and the prompt inspector.
        disable_streaming=role == "helper",
        default_headers={"X-Title": "MaKo Copilot"},
    )


def get_decision_model(settings: Settings | None = None) -> TypeSafeClassifier:
    s = settings or get_settings()
    with warnings.catch_warnings():  # TypeSafeClassifier is @beta; the warning is noise in the app console
        warnings.simplefilter("ignore", LangChainBetaWarning)
        return TypeSafeClassifier(model=s.decision_model, api_key=s.openrouter_api_key, base_url=OPENROUTER_DECISIONS_BASE_URL)
