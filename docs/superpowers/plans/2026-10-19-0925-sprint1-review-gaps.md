# 7.10 Sprint 1 Review Gaps (#55, #56, #57): Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Close the three points from the Sprint 1 review (`docs/sprint1_review.md`) that Sprint 2 had not yet addressed:
- an automatic fallback answer model with its price;
- an explicit account of how the RAGAs judge discriminates;
- a test guard that turns a forgotten mock into a loud failure.

**Architecture:**
- **#57:** an autouse fixture in `tests/conftest.py` patches httpx's sync and async transports. In offline tests, a request to a model provider's host raises and is recorded, and the test fails at teardown even if a client library swallowed the exception.
- **#55:** `stream_with_fallback()` in `src/agent.py` wraps `stream_turn()`. It moves to the next model only on a model-availability error (`errors.is_model_unavailable`) raised before any event, and announces the switch with a `fallback` event. `config.answer_models_with_fallback()` names the order. `app.py` uses it and shows the note in the answer.
- **#56:** `eval/judge_spread.py` computes per-metric spread from the committed `eval/results/*.json`. `docs/evaluation.md` gets a section "Does the judge discriminate?".

**Tech Stack:** as before; no new dependencies.

**Spec:** issues #55, #56, #57; `docs/sprint1_review.md` (reviewer feedback, paragraphs 2–4).

## Global Constraints

- Commits reference their issue; each issue's finishing commit ends with `Closes #N`. Push both repos after each task (`git push origin master && git push turing master:main`).
- Fallback only on **model availability** (`DENIED`, `UNAVAILABLE` in `src/errors.py`), never on rate limits, timeouts, credits or server errors: those would fail the same way on the next model, or cost twice.
- No retry after any event was yielded: a half-streamed answer or a tool that already ran must not repeat.
- Every model in the fallback order must have a price (`src/observability.py`); a test enforces it.
- Heavy jobs (live tests) run detached, one at a time (dev-plan › Risks › Low memory).

## Review Focus

1. **The selected answer model is the fallback itself.** Expected: fall back to the configured default instead, never to itself. Pinned in Task 2.
2. **The model fails after a tool already ran** (the second model call of a turn). Expected: no retry; the friendly error, as today. Pinned in Task 2.
3. **The fallback is unavailable too.** Expected: the original friendly error for the last model, with no loop. Pinned in Task 2.
4. **Offline tests that legitimately use the network,** e.g. Hugging Face tokenizer files for the chunker. Expected: unaffected, because only model-provider hosts are blocked. Covered by the full suite staying green in Task 1.
5. **The judge-spread numbers.** Expected: computed from committed files only, reproducible by the script. Pinned in Task 3.

---

### Task 1: Offline tests fail loudly on an unmocked model call (#57)

**Files:** `tests/conftest.py`, `tests/test_network_guard.py` (new).

- [ ] **Failing test** (`tests/test_network_guard.py`):

```python
import httpx
import pytest


def test_unmocked_openrouter_call_fails_loudly(no_model_network):
    with pytest.raises(RuntimeError, match="unmocked network call in an offline test"):
        httpx.Client().get("https://openrouter.ai/api/v1/models")
    assert no_model_network == ["GET openrouter.ai/api/v1/models"]
    no_model_network.clear()  # recorded on purpose; don't fail this test at teardown


async def _async_get():
    async with httpx.AsyncClient() as client:
        await client.get("https://openrouter.ai/api/v1/models")


def test_async_clients_are_guarded_too(no_model_network):
    import asyncio

    with pytest.raises(RuntimeError, match="unmocked network call"):
        asyncio.run(_async_get())
    no_model_network.clear()
```

- [ ] Run it. Expected: ERROR, because the fixture `no_model_network` is not found.
- [ ] **Implement** in `tests/conftest.py`:

```python
MODEL_HOSTS = ("openrouter.ai", "api.openai.com", "api.anthropic.com")


@pytest.fixture(autouse=True)
def no_model_network(request, monkeypatch):
    """Sprint 1 review: a forgotten mock must fail the test, not bill a request. Offline tests may not reach a model
    provider; the call raises, and the test fails at teardown even if a client library swallowed the exception."""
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

    sync_send, async_send = httpx.HTTPTransport.handle_request, httpx.AsyncHTTPTransport.handle_async_request

    def handle(self, req):
        return refuse(req) if blocked(req) else sync_send(self, req)

    async def handle_async(self, req):
        return refuse(req) if blocked(req) else await async_send(self, req)

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", handle)
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", handle_async)
    yield calls
    if calls:
        pytest.fail(f"unmocked network call(s) in an offline test: {calls}")
```

- [ ] Run `uv run pytest -q`. Expected: all pass. Commit `test: offline tests fail loudly on an unmocked model-provider call (#57)` with `Closes #57`. Push.

### Task 2: Automatic fallback answer model (#55)

**Files:** `src/errors.py`, `src/config.py`, `src/agent.py`, `app.py`, `.env.example`, `README.md`. Tests: `tests/test_errors.py`, `tests/test_config.py`, `tests/test_agent.py`, `tests/test_observability.py`, `tests/test_app.py`.

**Interfaces:**
- `errors.is_model_unavailable(error) -> bool`
- `Settings.answer_fallback_model: str = "anthropic/claude-haiku-4.5"`
- `config.answer_models_with_fallback(settings, selected) -> list[str]`
- `agent.stream_with_fallback(build, models, history, question, context, callbacks=None) -> Iterator[TurnEvent]`
- `TurnEvent.kind` gains `"fallback"` (`text` = the note, `tool` = the model now answering).

- [ ] **Failing tests:**
  - `errors`: `is_model_unavailable` is True for an `openai.PermissionDeniedError` (403), an `openai.NotFoundError` (404) and a 400 whose message names the model. It is False for `RateLimitError`, `APITimeoutError`, `InternalServerError` (500) and `ValueError`.
  - `config`:
    - `answer_models_with_fallback(s, "openai/gpt-6-luna") == ["openai/gpt-6-luna", "anthropic/claude-haiku-4.5"]`;
    - selected = the fallback → `[fallback, s.answer_model]`;
    - fallback = default = selected → `[selected]`.
  - `observability`: every model `answer_models_with_fallback` can return has a price.
  - `agent`, with fake builds:
    - (a) the first model raises a 404 before any event: the events are a `fallback` event, then the second model's text;
    - (b) the first model raises after yielding a `tool_start`: the error propagates and no second build happens;
    - (c) a `RateLimitError`: it propagates, no retry;
    - (d) both models are unavailable: the second error propagates.
  - `app` (AppTest): the patched `llm.get_chat_model` returns a model that raises `openai.NotFoundError` for `openai/gpt-6-luna` and answers for the fallback. The answer shows "not available" and the fallback model's name; no `st.error`.
- [ ] Run them. Expected: ImportError / AttributeError.
- [ ] **Implement:**
  - **`errors.py`:** `def is_model_unavailable(error): return friendly_error(error) in (DENIED, UNAVAILABLE)`.
  - **`config.py`:** add the setting, with a comment naming why (a different provider family from the default; price in observability), and the function.
  - **`agent.py`:**

```python
def stream_with_fallback(build, models, history, question, context, callbacks=None):
    """Sprint 1 review: keep the flow working when a model is withdrawn. Moves to the next model only on a
    model-availability error raised before anything was streamed, so no answer text or tool call repeats."""
    for i, model in enumerate(models):
        produced = False
        try:
            for event in stream_turn(build(model), history, question, context, callbacks):
                produced = True
                yield event
            return
        except Exception as error:
            if produced or i == len(models) - 1 or not is_model_unavailable(error):
                raise
            yield TurnEvent("fallback", text=f"_({model} is not available for this OpenRouter key; answered with {models[i + 1]}.)_\n\n", tool=models[i + 1])
```

  - **`app.py`:** call `copilot.stream_with_fallback(agent, config.answer_models_with_fallback(settings, answer_model), …)`, and treat `kind == "fallback"` like text: the note becomes part of the answer, with a status update.
  - **`.env.example`:** add `# ANSWER_FALLBACK_MODEL=anthropic/claude-haiku-4.5` with its comment on its own line.
  - **README:** add a Models-table row, plus a line under How it works.
- [ ] Run the suite; run the live suite detached (no live change is expected). Docs:
  - dev-plan Decisions row "Fallback answer model (7.10)", with the measured price of claude-haiku-4.5 ($0.0088 per ID-check question, Decisions › Model switcher);
  - a reflection bullet.

  Commit with `Closes #55`. Push.

### Task 3: Does the judge discriminate? (#56)

**Files:** `eval/judge_spread.py` (new), `tests/test_judge_spread.py` (new), `docs/evaluation.md`, `README.md`.

- [ ] **Failing test:**
  - `spread(rows)` returns, per metric: min, max, standard deviation, the number of questions at 1.00, and the number below 0.5. `None` values are ignored.
  - `load_rows(paths)` reads the `rows` of each committed result JSON.
  - Write the test with two tiny fake rows lists.
- [ ] **Implement the script.** `uv run python -m eval.judge_spread` prints a Markdown table:
  - over all committed runs: per metric, the spread across all question × run scores;
  - for the latest run alone.
- [ ] **Write `docs/evaluation.md` › "Does the judge discriminate?"**, with numbers from the script:
  - (1) the spread per metric;
  - (2) separations tied to real errors: the wrong deadline scored 0/0/0 (run 125230 and 144218), the contradicted source (baseline, faithfulness 0.60), the wrong language and the wrong ÜT;
  - (3) what did not discriminate: answer relevancy sits in a narrow band and is scale-dependent (0.86 Qwen vs 0.93 e5 on the same answers), so it is reported but not used for decisions;
  - (4) constraint vs decision: the key's allow-list is a constraint; choosing Sonnet (another model family, claim-by-claim checking, verified with probes) and keeping per-claim metrics instead of 1–5 scores is the engineering decision.
  - Link the section from the README's Evaluation part.
- [ ] Run the suite. Commit with `Closes #56`. Push.

### Task 4: Wrap-up

- [ ] dev-plan: tick 7.10 (task line with #55–#57), status line, Next steps.
- [ ] Final review by a fresh reviewer on the most capable model over this plan's range. Fix Important findings test-first, record the minors as deferred. Push both repos and verify they match.
