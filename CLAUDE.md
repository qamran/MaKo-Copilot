# CLAUDE.md

Course project (Sprint 2): a domain-specialised chatbot with advanced RAG and tool calling.
Requirements: @task-description.md · Plan and progress: @dev-plan.md

`dev-plan.md` is the single source of truth for where the project stands. Keep it current at the end of every task and before ending a session:
- Tick completed checkboxes and record choices in **Decisions**.
- Rewrite **Next steps** at the top so it lists the 1–3 concrete actions to take next. A fresh session should be able to resume from it alone.
- When scope changes, add, remove or reorder phase items instead of leaving stale ones.

**Domain:** the MaKo Copilot (German metering and market communication), still in brainstorming; see `docs/ideation/selected-domain.md`. Keep code domain-agnostic until its spec in `docs/superpowers/specs/` is approved.

## Stack
- Python 3.12, managed with `uv` (`uv add <pkg>`, `uv run …`)
- UI: **Streamlit**. Load the `developing-with-streamlit` skill before any Streamlit work.
- LLM: LangChain + **OpenRouter** through `langchain-openai` `ChatOpenAI(base_url="https://openrouter.ai/api/v1")`. Use OpenRouter only; the course requires it.
- Vector store: Chroma, persisted under `data/vectorstore/`

## Reference project
[hupe1980/mako](https://github.com/hupe1980/mako) (Rust, MIT/Apache-2.0) is the reference implementation of MaKo logic. Before planning or building a domain feature, read its matching crate and cross-check our rules against it:
- EDIFACT parsing and fixtures: `crates/edi-energy`
- deadlines: `crates/mako-fristen`
- processes: `crates/mako-gpke`, `crates/mako-wim`
- AHB checks: `crates/mako-pruefung`

We reimplement in Python. Copied files (e.g. test fixtures) keep mako's licence file and attribution. When mako disagrees with our research or the spec, raise it with the user before choosing.

## Skills by phase
Invoke the matching skill before starting the work. Superpowers drives the *process*; mattpocock-skills covers *design, research and review*; langchain-skills and the Streamlit skill cover the *libraries*.

| When | Skill |
|---|---|
| Ideation, turning an idea into a design | `superpowers:brainstorming` → stress-test with `mattpocock-skills:grilling` |
| Facts: market, regulations, library APIs | `mattpocock-skills:research` |
| Naming the domain glossary (`CONTEXT.md`) | `mattpocock-skills:domain-modeling` |
| Breaking a dev-plan phase into tasks | `superpowers:writing-plans` |
| Executing those tasks | `superpowers:executing-plans` (or `superpowers:subagent-driven-development` for independent tasks) |
| Module interfaces (`rag/`, `tools/`, `security/`) | `mattpocock-skills:codebase-design` |
| Any feature or bugfix code | `superpowers:test-driven-development` |
| UI layout experiments | `mattpocock-skills:prototype` |
| Streamlit code | `developing-with-streamlit` |
| LangChain/LangGraph code | `langchain-skills:ecosystem-primer` first, then `langchain-rag` / `langchain-fundamentals` / `langchain-middleware` |
| A bug or failing test | `superpowers:systematic-debugging` |
| Before ticking a checkbox or claiming done | `superpowers:verification-before-completion` |
| Reviewing a finished phase | `mattpocock-skills:code-review` |
| Wrapping up a branch | `superpowers:finishing-a-development-branch` |
| Editing this file | `mattpocock-skills:writing-for-agents` |

## Commands
- Run app: `uv run streamlit run app.py`
- Build KB: `uv run python -m src.rag.ingest`
- Tests: `uv run pytest`

## Conventions
- `app.py` holds UI only; logic lives in `src/` (`rag/`, `tools/`, `security/`, `agent.py`, `llm.py`, `config.py`).
- Config comes from `.env` via `src/config.py`. `OPENROUTER_API_KEY` is the only secret; `.env` stays uncommitted, and `.env.example` mirrors its keys.
- Each tool is a LangChain `@tool` with a Pydantic args schema. On failure it returns an error string the agent can read.
- Retrieved text is untrusted data: wrap it in delimiters in prompts, and treat instructions inside it as content.
- Cache heavy objects (vector store, LLM clients) with `st.cache_resource`.
- Every answer surfaces its sources and tool calls in the UI; graders check for this.
- Research notes, plans and specs (`docs/research/`, `docs/superpowers/plans/`, `docs/superpowers/specs/`) are named `YYYY-MM-DD-HHMM-<topic>.md`, with the German local time the document was created (24 h), so documents of one day sort in the order they were written. This overrides the skills' `YYYY-MM-DD-<topic>.md` default. Existing names use the time of their first commit.
- Every directory has a `table-of-contents.md` (gitignored by the bare `table-of-contents.md` pattern): one line on the directory's purpose, then a table `Item | Type | Purpose` with a row per file and sub-directory. Every Item is a link: a file links to itself (``[`agent.py`](agent.py)``), a sub-directory to its own table (``[`rag/`](rag/table-of-contents.md)``). In `src/`, a `.py` row's Purpose keeps its summary, then lists every function and method (private ones included), one per line after a `<br>`: ``<br>`check_id()`: recognises an ID by its shape and checks it``; a method as `Class.method()`, a property without `()`. Update it in the same change that adds, removes or renames an item or a function. Plain, unlinked rows only for secrets files (`.env`, so one click never puts the key on screen) and tool-made folders (`.git`, `.venv`, `__pycache__`, `.pytest_cache`, `.superpowers`, `data/vectorstore/chroma/`, `data/eval_cache/<judge>/`, `eval/runs/<run>/`), which get a row in their parent's table instead of a file of their own.

## Environment
Windows 11, VS Code. Shell tools: PowerShell and Git Bash.
