"""Per-turn token usage and cost, the prompt trace for the inspector, and structured turn logs (spec §10)."""

import json
import threading
import time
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



_ROLES = {"system": "system", "human": "user", "ai": "assistant", "tool": "tool"}


def _message(message) -> dict:
    content = message.content if isinstance(message.content, str) else json.dumps(message.content, ensure_ascii=False)
    calls = [{"name": c["name"], "args": c["args"]} for c in getattr(message, "tool_calls", None) or []]
    return {"role": _ROLES.get(message.type, message.type), "content": content, "tool_calls": calls,
            "name": (getattr(message, "name", None) or "") if message.type == "tool" else ""}


@dataclass
class ModelCall:
    """One chat-model call: the messages exactly as sent and the reply. Kept in the session only (they quote passages)."""

    role: str  # "answer" (the agent's model) or "helper" (a model called inside a tool: query rewriting)
    model: str
    sent: list[dict]
    reply: dict | None = None  # {"content", "tool_calls"}; None until the call ends or when it failed
    input_tokens: int = 0
    output_tokens: int = 0
    finish_reason: str = ""
    seconds: float | None = None
    error: str = ""
    started: float = field(default=0.0, repr=False)


class PromptTrace(BaseCallbackHandler):
    """Records every chat-model call of a turn for the prompt inspector, in the order the calls started."""

    def __init__(self):
        self.calls: list[ModelCall] = []
        self._open: dict = {}  # run id -> call
        self._lock = threading.Lock()  # parallel tool calls run their helper calls on other threads

    def on_chat_model_start(self, serialized, messages, *, run_id=None, metadata=None, **kwargs) -> None:
        params = kwargs.get("invocation_params") or {}
        role = "answer" if (metadata or {}).get("langgraph_node") == "model" else "helper"
        call = ModelCall(role, params.get("model") or params.get("model_name") or "", [_message(m) for m in messages[0]],
                         started=time.perf_counter())
        with self._lock:
            self.calls.append(call)
            self._open[run_id] = call

    def on_llm_end(self, response, *, run_id=None, **kwargs) -> None:
        with self._lock:
            call = self._open.pop(run_id, None)
        if call is None:
            return
        call.seconds = round(time.perf_counter() - call.started, 2)
        generation = response.generations[0][0] if response.generations and response.generations[0] else None
        message = getattr(generation, "message", None)
        if message is not None:
            reply = _message(message)
            call.reply = {"content": reply["content"], "tool_calls": reply["tool_calls"]}
            meta = getattr(message, "usage_metadata", None) or {}
            call.input_tokens, call.output_tokens = meta.get("input_tokens", 0), meta.get("output_tokens", 0)
            info = {**(getattr(generation, "generation_info", None) or {}), **(message.response_metadata or {})}
            call.finish_reason = str(info.get("finish_reason") or "")

    def on_llm_error(self, error, *, run_id=None, **kwargs) -> None:
        with self._lock:
            call = self._open.pop(run_id, None)
        if call is not None:
            call.seconds = round(time.perf_counter() - call.started, 2)
            call.error = f"{type(error).__name__}: {error}"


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
