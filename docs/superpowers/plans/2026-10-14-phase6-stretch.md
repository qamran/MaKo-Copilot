# Phase 6 (stretch): Conversation Export and Model Switcher — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the two cheap stretch items once Phase 7 is closed:
- **6.2:** export the conversation as JSON and Markdown, with sources, tool calls and usage (easy optional "conversation export";
  the formats also count toward the medium "export in various formats").
- **6.3:** a sidebar switch for the answer model (medium optional "multi-model support").

**6.1 RAGAs is not in this plan.** It needs a judge model (real OpenRouter cost) and a curated Q/A set, so it waits for the user's decision.

**Architecture:**
- **`src/export.py`** turns `st.session_state.messages` (plain dicts holding `RetrievalResult`/`ToolRecord` artifacts and `TurnUsage`) into JSON-safe dicts. From those it renders JSON and Markdown. It has no streamlit import. `app.py` adds two `st.download_button`s in the sidebar.
- **Model switcher.**
  - `llm.get_chat_model(role, settings=None, model=None)` takes an optional model override.
  - `ANSWER_MODELS` lists the selectable answer models: the configured default first, then the models the D2 decision allows.
  - `app.py` caches one agent per model (`st.cache_resource` keyed by the model name) and shows a `st.selectbox`.
  - Prices for every selectable model must be in `PRICES_PER_MTOK`, so the cost stays known.

**Tech Stack:** as before; no new dependencies.

**Spec:** [`docs/superpowers/specs/2026-10-13-mako-copilot-design.md`](../specs/2026-10-13-mako-copilot-design.md) §2 (stretch row), §8 (sidebar). dev-plan Phase 6 (6.2 #35, 6.3 #36), Decisions D2 (allowed answer models).

## Global Constraints

- All earlier constraints apply:
  - push to both repos after each task;
  - `Closes #N` on the finishing commit;
  - `app.py` is UI only;
  - `src/` never imports streamlit.
- Exports contain what the user saw: question, answer, citations (title, section, page, score), tool name, input and output, and tokens/cost. **No passage full texts** (licensed EDI@Energy content must not leave the app in bulk), and no keys.
- Every selectable model has a price in `src/observability.py`; a test enforces it.
- The README, the requirement map and the test counts are updated in the task that changes them (`tests/test_docs.py` must stay green).

## Review Focus

1. **Export of a conversation with refusals, errors and an empty-KB turn** (messages without artifacts). It must not crash, and these turns must be marked. Pinned in Task 1.
2. **Export after a pasted EDIFACT message:** the paste is the user's own text, so it is included. Passage texts are excluded. Pinned in Task 1.
3. **Switching the model mid-conversation:** the history continues, the new model answers, and the usage shows the new model's name. Pinned in Task 2.
4. **A selected model the key does not allow:** the friendly "model not available" message, not a crash. Covered by `friendly_error` (existing test) and pinned by an app test in Task 2.

---

### Task 1: Conversation export (#35)

**Files:**
- Create: `src/export.py`, `tests/test_export.py`
- Modify: `app.py` (sidebar download buttons), `README.md` (requirement map row), `tests/test_app.py`

**Interfaces:**
- Produces:
  - `export_records(messages: list[dict]) -> list[dict]`
  - `to_json(messages) -> str`
  - `to_markdown(messages) -> str`

- [ ] **Step 1: Failing unit tests** (`tests/test_export.py`)

Build messages the way `app.py` stores them:
- a user turn;
- an assistant turn with one `RetrievalResult` (two `ScoredChunk`s with metadata `title/section/page`, `first_citation=1`);
- a `ToolRecord` card dict `{"tool", "artifact", "duration_s", "content", "ok"}`;
- a `TurnUsage`;
- a refused pair (`skip_history`);
- an error turn (`error: True`).

Assert:
- `export_records` gives one record per message, with `role`, `content`, and for answers `sources` = `[{"n": 1, "title", "section", "page", "score"}, …]`, `tools` = `[{"tool", "input", "output", "ok", "duration_s"}]` and `usage` = `{"tokens", "cost_usd", "by_model"}`;
- refused/failed messages carry `"status": "refused"` / `"error"`;
- the chunk `text` appears nowhere in `to_json(...)` or `to_markdown(...)`;
- `json.loads(to_json(...))` round-trips;
- the Markdown has `## You` / `## MaKo Copilot` headings and a `Sources` list with `[1] title · section · p. 3`.

Run `uv run pytest tests/test_export.py -v`. Expected: FAIL (`ModuleNotFoundError`).

- [ ] **Step 2: Implement `src/export.py`**

```python
"""Conversation export (JSON, Markdown): what the user saw, without passage texts (licensed content stays in the app)."""

import json
from datetime import UTC, datetime

from src.rag.retriever import RetrievalResult
from src.tools.common import ToolRecord


def _sources(results) -> list[dict]:
    return [
        {"n": r.first_citation + i, "title": c.metadata.get("title"), "section": c.metadata.get("section"),
         "page": c.metadata.get("page"), "score": round(c.score, 3)}
        for r in results for i, c in enumerate(r.chunks)
    ]


def _tools(cards) -> list[dict]:
    out = []
    for card in cards:
        artifact = card.get("artifact")
        if isinstance(artifact, ToolRecord):
            out.append({"tool": card["tool"], "input": artifact.input, "output": artifact.output, "ok": artifact.ok,
                        "duration_s": card.get("duration_s")})
        elif isinstance(artifact, RetrievalResult):
            out.append({"tool": card["tool"], "input": {"queries": artifact.steps.queries, "filters": artifact.steps.filters},
                        "output": f"{len(artifact.chunks)} passages", "ok": True, "duration_s": card.get("duration_s")})
        else:
            out.append({"tool": card["tool"], "input": None, "output": card.get("content", "")[:500], "ok": False,
                        "duration_s": card.get("duration_s")})
    return out


def export_records(messages: list[dict]) -> list[dict]:
    records = []
    for m in messages:
        record = {"role": m["role"], "content": m["content"]}
        if m.get("error"):
            record["status"] = "error"
        elif m.get("skip_history"):
            record["status"] = "refused"
        if m.get("results") is not None:
            record["sources"] = _sources(m["results"])
            record["tools"] = _tools(m.get("tools", []))
        if m.get("usage") is not None:
            u = m["usage"]
            record["usage"] = {"tokens": u.total_tokens, "cost_usd": u.cost, "by_model": u.by_model}
        records.append(record)
    return records


def to_json(messages) -> str:
    payload = {"exported_at": datetime.now(UTC).isoformat(timespec="seconds"), "messages": export_records(messages)}
    return json.dumps(payload, ensure_ascii=False, indent=2, default=str)


def to_markdown(messages) -> str:
    lines = ["# MaKo Copilot conversation", ""]
    for r in export_records(messages):
        lines += [f"## {'You' if r['role'] == 'user' else 'MaKo Copilot'}" + (f" ({r['status']})" if "status" in r else ""), "",
                  r["content"], ""]
        if r.get("tools"):
            lines += ["**Tool calls:** " + ", ".join(t["tool"] for t in r["tools"]), ""]
        if r.get("sources"):
            lines += ["**Sources:**", *[f"- [{s['n']}] {s['title']} · {s['section']} · p. {s['page']}" for s in r["sources"]], ""]
        if r.get("usage"):
            cost = "n/a" if r["usage"]["cost_usd"] is None else f"${r['usage']['cost_usd']:.4f}"
            lines += [f"_{r['usage']['tokens']:,} tokens · {cost}_", ""]
    return "\n".join(lines)
```

Run the tests. Expected: PASS.

- [ ] **Step 3: Failing app test**

In `tests/test_app.py`:
1. Ask one question.
2. Assert the sidebar has two download buttons, with keys `export_json` and `export_md`.
3. Read `at.session_state.messages`; check that `to_json` of it contains the answer text.

AppTest exposes download buttons as unknown elements, so assert on the elements' presence with `at.sidebar.get("download_button")`. If that API is unavailable in Streamlit 1.65, assert their labels in `at.sidebar.markdown`/`button` (check the installed AppTest API first; load the `developing-with-streamlit` skill).

Run; expect FAIL.

- [ ] **Step 4: Wire the buttons into `app.py`**

At the end of the sidebar (next to `render_usage_box()`), only when there are messages:

```python
def render_export() -> None:
    messages = st.session_state.get("messages") or []
    if not messages:
        return
    with usage_box:
        st.subheader("Export")
        st.download_button("Conversation as JSON", export.to_json(messages), "mako-copilot.json", "application/json",
                           key="export_json", width="stretch")
        st.download_button("Conversation as Markdown", export.to_markdown(messages), "mako-copilot.md", "text/markdown",
                           key="export_md", width="stretch")
```

Call it after `render_usage_box()`. Run the app tests; expect PASS.

- [ ] **Step 5: README, suite, commit**

- Add the requirement-map row `| *Easy:* conversation export (JSON, Markdown) | src/export.py, sidebar **Export** |`.
- Run `uv run pytest -q` and `uv run pytest tests/test_docs.py -q`.
- Tick 6.2.
- Commit `feat(ui): conversation export as JSON and Markdown without passage texts (#35)` with `Closes #35`, and push to both repos.

---

### Task 2: Answer-model switcher (#36)

**Files:**
- Modify: `src/llm.py`, `src/config.py`, `src/observability.py` (prices), `app.py`, `README.md`
- Test: `tests/test_llm.py`, `tests/test_observability.py`, `tests/test_app.py`

**Interfaces:**
- Produces:
  - `llm.get_chat_model(role, settings=None, model: str | None = None)`
  - `config.ANSWER_MODELS: tuple[str, ...]` = `("openai/gpt-6-luna", "anthropic/claude-haiku-4.5", "anthropic/claude-sonnet-5.5")` (D2's allowed answer models)
  - `config.answer_model_choices(settings) -> list[str]`: the configured `answer_model` first, then the rest of `ANSWER_MODELS` without duplicates

- [ ] **Step 1: Failing tests**
  - `test_llm.py`:
    - `get_chat_model("answer", settings, model="anthropic/claude-haiku-4.5").model_name == "anthropic/claude-haiku-4.5"`;
    - without `model`, the setting is used (existing test).
  - `test_config.py`: `answer_model_choices` puts a custom `ANSWER_MODEL` first and lists each model once.
  - `test_observability.py`: every model in `answer_model_choices(Settings(_env_file=None))` has `price_for(model) is not None`.
  - `test_app.py`:
    - the sidebar selectbox `key="answer_model"` lists the choices;
    - selecting the second model and asking makes `llm.get_chat_model` receive `model=<second>`. Monkeypatch it to record the argument.

  Run; expect FAIL.

- [ ] **Step 2: Implement**
  - `llm.get_chat_model`: `models = {"helper": s.helper_model, "answer": model or s.answer_model}`. Reject `model` for the helper role with `ValueError`.
  - `config.py`: `ANSWER_MODELS` and `answer_model_choices`.
  - `observability.PRICES_PER_MTOK`: already has the three models. Re-check them against `https://openrouter.ai/api/v1/models` and update the date comment.
  - `app.py`:
    - in the sidebar under **Retrieval**, add a new **Model** subheader with `answer_model = st.selectbox("Answer model", config.answer_model_choices(config.get_settings()), key="answer_model")`;
    - `agent(model_name)` becomes `@st.cache_resource def agent(model_name: str): return copilot.build_agent(llm.get_chat_model("answer", model=model_name))`;
    - `run_turn` passes `agent(answer_model)`.
  - README › Models: say that the sidebar can switch the answer model at runtime, and add the requirement-map row `*Medium:* multi-model support`.

- [ ] **Step 3: Live check**

Ask one question with each selectable model (about $0.01–0.03, mostly Sonnet). Expected:
- answers in the question's language;
- the tool calls work;
- the usage shows the chosen model.

If a model is refused by the key, drop it from `ANSWER_MODELS` and note it in Decisions.

- [ ] **Step 4: Suite, commit, push**

- Run `uv run pytest -q` and `uv run pytest tests/test_docs.py -q`.
- Tick 6.3.
- Add a Decisions row: "Model switcher: answer model only; helper and Jev fixed (calibration)".
- Commit `feat(ui): answer-model switcher in the sidebar (#36)` with `Closes #36`, and push to both repos.

---

### Task 3: Close the stretch round

- Update the README test counts (offline and live) from a fresh `uv run pytest -q` run.
- Update the dev-plan Status and **Next steps**: 6.1 RAGAs awaits the user's decision (cost and effort); after that, schedule the project review.
- Run an independent review over the Phase 6 commits only (small diff): a fresh reviewer on the most capable model. Fix Critical/Important findings test-first.
