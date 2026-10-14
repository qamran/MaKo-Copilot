"""Per-turn token usage and cost, and structured turn logs (spec §10)."""

import json
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from langchain_core.callbacks import BaseCallbackHandler

# USD per 1M tokens (input, output), from https://openrouter.ai/api/v1/models on 2026-10-14.
# Jev is not listed with a fixed price there (only `typesafe/jev-router`, variable): input from the D11 spike, output unknown.
PRICES_PER_MTOK: dict[str, tuple[float, float]] = {
    "openai/gpt-6-luna": (0.10, 0.50),
    "typesafe/jev-1.13": (0.04, 0.0),
    "anthropic/claude-haiku-4.5": (1.00, 5.00),
    "anthropic/claude-sonnet-5.5": (2.00, 10.00),
}


def price_for(model: str) -> tuple[float, float] | None:
    """Exact id, or the longest known id the reported name starts with (OpenRouter may append a date)."""
    if model in PRICES_PER_MTOK:
        return PRICES_PER_MTOK[model]
    matches = [known for known in PRICES_PER_MTOK if model.startswith(known)]
    return PRICES_PER_MTOK[max(matches, key=len)] if matches else None


@dataclass
class TurnUsage:
    by_model: dict[str, list[int]] = field(default_factory=dict)  # model -> [input tokens, output tokens]
    # Parallel search_kb calls add usage from LangGraph worker threads.
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False, compare=False)

    def add(self, model: str, input_tokens: int, output_tokens: int) -> None:
        with self._lock:
            counts = self.by_model.setdefault(model, [0, 0])
            counts[0] += input_tokens
            counts[1] += output_tokens

    def merge(self, other: "TurnUsage") -> None:
        for model, (i, o) in other.by_model.items():
            self.add(model, i, o)

    @property
    def input_tokens(self) -> int:
        return sum(i for i, _ in self.by_model.values())

    @property
    def output_tokens(self) -> int:
        return sum(o for _, o in self.by_model.values())

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    @property
    def cost(self) -> float | None:
        """USD, or None when a model has no known price."""
        total = 0.0
        for model, (i, o) in self.by_model.items():
            price = price_for(model)
            if price is None:
                return None
            total += (i * price[0] + o * price[1]) / 1e6
        return total


class UsageCallback(BaseCallbackHandler):
    """Collects usage_metadata from every chat-model call in a run, nested calls inside tools included."""

    def __init__(self, usage: TurnUsage):
        self.usage = usage
        self.models: dict = {}  # run id -> requested model

    def on_chat_model_start(self, serialized, messages, *, run_id=None, **kwargs) -> None:
        # The requested model, because streamed chunks concatenate response_metadata strings (OpenRouter's model_name doubles).
        params = kwargs.get("invocation_params") or {}
        model = params.get("model") or params.get("model_name")
        if model and run_id is not None:
            self.models[run_id] = model

    def on_llm_end(self, response, *, run_id=None, **kwargs) -> None:
        requested = self.models.pop(run_id, None)
        for generations in response.generations:
            for generation in generations:
                message = getattr(generation, "message", None)
                meta = getattr(message, "usage_metadata", None)
                if meta:
                    model = requested or (message.response_metadata or {}).get("model_name") or "unknown"
                    self.usage.add(model, meta.get("input_tokens", 0), meta.get("output_tokens", 0))


_current: ContextVar[TurnUsage | None] = ContextVar("turn_usage", default=None)


@contextmanager
def recording(usage: TurnUsage) -> Iterator[TurnUsage]:
    """Classifier calls inside this block add their usage to `usage`."""
    token = _current.set(usage)
    try:
        yield usage
    finally:
        _current.reset(token)


def record_classifier(response, fallback_model: str = "typesafe/jev") -> None:
    """Add a TypeSafe ClassifierResponse's usage to the current turn (no-op outside `recording`)."""
    usage = _current.get()
    reported = getattr(response, "usage", None)
    if usage is None or reported is None:
        return
    usage.add(getattr(response, "model", None) or fallback_model, reported.input_tokens or 0, reported.output_tokens or 0)


# Only metadata: never message text, passages, tool output or secrets.
LOG_FIELDS = {
    "turn_id", "session_id", "outcome", "latency_s", "message_chars", "is_edifact",
    "guard", "tools", "tokens", "cost_usd", "error_type",
}
_lock = threading.Lock()


def log_turn(log_dir: Path, **fields) -> None:
    """Append one JSON line to log_dir/turns.jsonl. Unknown fields raise, so a message body cannot slip in."""
    unknown = set(fields) - LOG_FIELDS
    if unknown:
        raise ValueError(f"not a log field: {', '.join(sorted(unknown))}")
    record = {"ts": datetime.now(UTC).isoformat(timespec="milliseconds"), **fields}
    log_dir.mkdir(parents=True, exist_ok=True)
    with _lock, (log_dir / "turns.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
