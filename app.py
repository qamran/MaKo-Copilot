"""MaKo Copilot — Streamlit UI. UI only: logic lives in src/."""

import json
import time
import uuid

import streamlit as st
from pydantic import ValidationError

from src import agent as copilot
from src import config, examples, export, llm, observability
from src.errors import friendly_error
from src.rag import bm25 as keyword
from src.rag import grading, query_translation, store
from src.rag.retriever import RetrievalOptions, RetrievalResult
from src.rag.search_tool import RagContext
from src.security import injection, validation
from src.tools.common import ToolRecord

st.set_page_config(page_title="MaKo Copilot", page_icon="⚡")

try:
    config.get_settings()
except ValidationError:
    st.error("OPENROUTER_API_KEY is missing or empty. Copy `.env.example` to `.env`, set your OpenRouter key, and restart the app.")
    st.stop()


@st.cache_resource
def knowledge_base():
    return store.open_store(config.get_settings())


def chunks_file():
    return config.get_settings().vectorstore_dir / "chunks.jsonl"


@st.cache_resource
def bm25_index(modified: float):
    """Keyed on the file's modification time, so a re-ingest is picked up without a restart."""
    return keyword.BM25Index.load(chunks_file())


def current_bm25():
    path = chunks_file()
    return bm25_index(path.stat().st_mtime if path.exists() else 0.0)


@st.cache_resource
def agent(model_name: str, max_searches: int = copilot.MAX_SEARCHES):
    """One agent per answer model and search limit; the sidebar picks both."""
    return copilot.build_agent(llm.get_chat_model("answer", model=model_name), max_searches=max_searches)


@st.cache_resource
def rewriter():
    return query_translation.make_rewriter(llm.get_chat_model("helper"))


@st.cache_resource
def grader():
    return grading.make_grader(llm.get_decision_model())


@st.cache_resource
def input_guard():
    s = config.get_settings()
    return injection.make_guard(llm.get_decision_model(), s.guard_injection_threshold, s.guard_off_topic_threshold)


def history_for_agent(messages) -> list[tuple[str, str]]:
    """Earlier turns for the agent: refused and failed turns are left out, so their text never reaches the model."""
    return [
        (m["role"], validation.delimit_paste(m["content"]) if m["role"] == "user" else m["content"])
        for m in messages
        if not m.get("skip_history")
    ]


EMPTY_KB = "The knowledge base is empty. Build it first with `uv run python -m src.rag.sources`, then `uv run python -m src.rag.ingest`."


def usage_text(usage) -> str:
    cost = "cost n/a" if usage.cost is None else f"${usage.cost:.4f}"
    return f"{usage.total_tokens:,} tokens · {cost} · " + ", ".join(usage.by_model)


def render_usage_box() -> None:
    with usage_box:
        st.subheader("Usage")
        session = st.session_state.get("session_usage") or observability.TurnUsage()
        st.metric("Session tokens", f"{session.total_tokens:,}")
        st.metric("Session cost", "n/a" if session.cost is None else f"${session.cost:.4f}")
        messages = st.session_state.get("messages") or []
        if messages:  # passage texts stay in the app; see src/export.py
            st.subheader("Export")
            st.download_button("Conversation as JSON", export.to_json(messages), "mako-copilot.json",
                               "application/json", key="export_json", width="stretch", on_click="ignore")
            st.download_button("Conversation as Markdown", export.to_markdown(messages), "mako-copilot.md",
                               "text/markdown", key="export_md", width="stretch", on_click="ignore")
            st.button("New conversation", key="new_conversation", icon=":material/add_comment:", width="stretch",
                      on_click=new_conversation, help="Clears the chat and the session's usage; keeps your settings.")


def render_tool_cards(tools) -> None:
    if not tools:
        return
    with st.expander(f"Tool calls ({len(tools)})"):
        for call in tools:
            artifact, duration = call["artifact"], call["duration_s"]
            took = f" · {duration:.2f} s" if duration is not None else ""
            if isinstance(artifact, RetrievalResult):  # search_kb: its details are in the RAG-steps panel
                st.markdown(f"**🔎 {call['tool']}**{took} · {len(artifact.chunks)} passages (see RAG steps)")
            elif isinstance(artifact, ToolRecord):
                status = "" if artifact.ok else " · ⚠️ failed"
                st.markdown(f"**🛠 {call['tool']}**{took}{status}")
                st.json(artifact.input, expanded=False)
                output = artifact.output
                if isinstance(output, dict) and output.get("segments"):
                    st.json({k: v for k, v in output.items() if k != "segments"}, expanded=True)
                    st.dataframe(output["segments"], hide_index=True)
                elif isinstance(output, dict):
                    st.json(output, expanded=True)
                else:
                    st.markdown(str(output))
            else:  # the call was rejected before the tool ran (e.g. invalid arguments)
                st.markdown(f"**🛠 {call['tool']}**{took} · ⚠️ failed")
                st.markdown(f"`{call.get('content', '')[:500]}`")


def render_rag_steps(results) -> None:
    with st.expander(f"RAG steps ({len(results)} search{'es' if len(results) != 1 else ''})"):
        for n, result in enumerate(results, start=1):
            s = result.steps
            lines = [
                f"**Search {n}** · queries: " + " | ".join(f"`{q}`" for q in s.queries),
                f"filters: {s.filters or 'none'}" + (" · no hits with filters, searched without them" if s.fallback_used else ""),
                f"vector hits: {s.vector_hits} · BM25: {s.bm25_hits if s.hybrid else 'off'}",
            ]
            if s.grades:
                lines.append(
                    f"Jev graded {s.candidates} candidates · below threshold: {s.dropped_by_grade}"
                    f" · per-step cap: {s.capped_by_step} · kept by grade: "
                    + ", ".join(f"{c.grade:.2f}" for c in result.chunks if c.grade is not None)
                    + f" · RRF ranks: {', '.join(map(str, s.rrf_ranks))}"
                )
            elif s.capped_by_step:
                lines.append(f"per-step cap: {s.capped_by_step}")
            for label, error in (("query rewriting", s.rewrite_error), ("vector search", s.vector_error), ("grading", s.grading_error)):
                if error:
                    lines.append(f"⚠️ {label} skipped: {error}")
            st.markdown("  \n".join(lines))


def render_sources(results) -> None:
    # Numbers come from the tool (first_citation), so they match the [n] the model cited, also for parallel searches.
    numbered = [(r.first_citation + i, c) for r in results for i, c in enumerate(r.chunks)]
    with st.expander(f"Fundstellen ({len(numbered)})"):
        if not numbered:
            st.markdown("No matching passages in the knowledge base.")
        for n, c in numbered:
            m = c.metadata
            score = "BM25 only" if c.score == 0.0 else f"score {c.score:.2f}"
            grade = f" · grade {c.grade:.2f}" if c.grade is not None else ""
            st.markdown(f"**[{n}] {m.get('title', '?')}** · {m.get('section', '')} · p. {m.get('page', '?')} · {score}{grade}")
            st.caption(c.text[:800])


FINISH = {"tool_calls": "tool call", "stop": "answer", "length": "cut off at the length limit"}


def _code(text: str, language: str | None = None) -> None:
    long = text.count("\n") > 15 or len(text) > 1500
    st.code(text, language=language, wrap_lines=True, height=300 if long else "content")


def render_prompt_inspector(trace) -> None:
    """Every model call of the turn: the messages exactly as sent and what came back."""
    with st.expander(f"Prompt and response ({len(trace)} model call{'' if len(trace) == 1 else 's'})"):
        st.caption("Exactly what each model call received and returned. Kept in this session only: never logged or "
                   "exported, because tool results quote licensed passages.")
        for n, call in enumerate(trace, start=1):
            if call.error:
                outcome = "error"
            elif call.reply and call.reply["tool_calls"]:
                outcome = "tool call"
            else:
                outcome = FINISH.get(call.finish_reason, call.finish_reason or "answer")
            role = "answer model" if call.role == "answer" else "helper model (query rewriting)"
            parts = [f"**Call {n}** · {role} · `{call.model or 'unknown model'}`",
                     f"{call.input_tokens:,} → {call.output_tokens:,} tokens"]
            if call.seconds is not None:
                parts.append(f"{call.seconds:.1f} s")
            st.markdown(" · ".join([*parts, f"finished with: {outcome}"]))
            st.markdown("*Sent:*")
            for message in call.sent:
                st.caption(message["role"] + (f" · {message['name']}" if message["name"] else ""))
                if message["content"]:
                    _code(message["content"])
                if message["tool_calls"]:
                    _code(json.dumps(message["tool_calls"], ensure_ascii=False, indent=2), "json")
            st.markdown("*Returned:*")
            if call.error:
                st.markdown(f"⚠️ {call.error}")
            elif call.reply:
                if call.reply["content"]:
                    _code(call.reply["content"])
                if call.reply["tool_calls"]:
                    _code(json.dumps(call.reply["tool_calls"], ensure_ascii=False, indent=2), "json")
            if n < len(trace):
                st.divider()


def new_conversation() -> None:
    """Starts over without a page reload: history, usage and the log's session id are reset; the sidebar settings and
    the rate limiter stay (resetting the limiter here would be a way around it)."""
    st.session_state.messages = []
    st.session_state.session_usage = observability.TurnUsage()
    st.session_state.session_id = uuid.uuid4().hex[:12]
    st.session_state.pop("pending_example", None)


def choose_example(index: int) -> None:
    # A callback runs before the rerun, so the welcome grid is already gone when the example's turn starts.
    st.session_state.pending_example = examples.example_prompt(index)


with st.sidebar:
    st.info("Operational help, not legal advice. The cited PDF is binding.")
    examples_box = st.container()  # filled at the end, once this run's turn is in the history
    st.subheader("Model")
    answer_model = st.selectbox("Answer model", config.answer_model_choices(config.get_settings()), key="answer_model")
    st.subheader("Retrieval")
    multi_query = st.toggle(
        "Query rewriting (multi-query)", value=True, key="multi_query",
        help="Rewrites your question into 3 German search queries (abbreviations expanded, formal terms) and searches all 4. "
             "Off: only the question as typed. Costs one helper-model call per search.",
    )
    use_filters = st.toggle(
        "Metadata filters", value=True, key="use_filters",
        help="Searches only the message type and document type the agent picked (e.g. APERAK, AHB). "
             "Off: the whole knowledge base. No hits with a filter: searched again without it.",
    )
    hybrid = st.toggle(
        "Hybrid search (BM25 + vector)", value=True, key="hybrid",
        help="Adds keyword search (BM25) to meaning-based vector search, so exact codes like Z29 or 55001 are found. "
             "Off: vector search only.",
    )
    grade = st.toggle(
        "Relevance grading (Jev)", value=True, key="grade",
        help="Jev scores each candidate passage against your question, drops unrelated ones and puts the best first. "
             "Off: ranking by search scores only. Costs one Jev request per search.",
    )
    k = st.slider(
        "Passages per search", min_value=3, max_value=12, value=6, key="k",
        help="The most passages one search returns to the model. A search can return fewer when passages are graded unrelated.",
    )
    max_searches = st.slider(
        "Searches per question", min_value=1, max_value=8, value=copilot.MAX_SEARCHES, key="max_searches",
        help="After this many knowledge-base searches the agent answers from the passages it has found.",
    )
    st.subheader("Inspect")
    show_inspector = st.toggle(
        "Show prompt inspector", key="prompt_inspector",
        help="Adds 'Prompt and response' under each answer: the exact messages every model call received (system prompt, "
             "history, your question, tool results) and what it returned. Session only; never logged or exported.",
    )
    usage_box = st.container()

st.title("MaKo Copilot")
st.caption("Operational help for German market communication. Not legal advice.")

if "messages" not in st.session_state:
    st.session_state.messages = []
if "session_usage" not in st.session_state:
    st.session_state.session_usage = observability.TurnUsage()

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if message.get("fallback_note"):
            st.caption(message["fallback_note"])
        if message.get("error"):
            st.error(message["content"])
        else:
            st.markdown(message["content"])
        if message.get("results") is not None:
            render_tool_cards(message.get("tools", []))
            render_rag_steps(message["results"])
            render_sources(message["results"])
        if message.get("usage") is not None:
            st.caption(usage_text(message["usage"]))
        if show_inspector and message.get("trace"):
            render_prompt_inspector(message["trace"])


def log(outcome: str, started: float, **fields) -> None:
    """One JSON line per turn: metadata only, never the message text. A failing log never breaks the answer."""
    try:
        observability.log_turn(
            config.get_settings().log_dir, turn_id=uuid.uuid4().hex[:12], session_id=st.session_state.session_id,
            outcome=outcome, latency_s=round(time.perf_counter() - started, 3), **fields,
        )
    except (OSError, TypeError, ValueError):  # disk, permissions, or a value json cannot encode
        pass


def guard_fields(decision) -> dict:
    return {"heuristics": decision.heuristics, "injection": decision.injection, "topic": decision.topic,
            "off_topic": decision.off_topic, "error": bool(decision.error)}


def run_turn(question: str, is_edifact: bool, started: float) -> None:
    usage = observability.TurnUsage()
    fields = {"outcome": "error"}
    try:
        with observability.recording(usage):
            fields = _run_turn(question, usage)
    except Exception as error:  # a failure before the stream (guard, store, index): friendly, never a traceback
        st.error(friendly_error(error))
        if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
            st.session_state.messages[-1].update(skip_history=True, status="error")
        st.session_state.messages.append(
            {"role": "assistant", "content": friendly_error(error), "skip_history": True, "error": True, "status": "error"}
        )
        fields = {"outcome": "error", "error_type": type(error).__name__}
    finally:
        st.session_state.session_usage.merge(usage)
        log(started=started, message_chars=len(question), is_edifact=is_edifact,
            tokens=usage.by_model, cost_usd=usage.cost, **fields)


def _run_turn(question: str, usage) -> dict:
    """Runs one turn and returns its log fields (outcome, guard, tools, error type)."""
    history = history_for_agent(st.session_state.messages)
    previous = next((content for role, content in reversed(history) if role == "user"), None)
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        status = st.status("Checking input…", expanded=False)
        decision = input_guard()(question, previous)
        if decision.error:
            st.caption(f"⚠️ Input check limited to pattern rules: {decision.error}")
        if not decision.allowed:
            status.update(label="Refused", state="complete")
            refusal = injection.REFUSALS[decision.reason]
            st.markdown(refusal)
            st.session_state.messages[-1].update(skip_history=True, status="refused")
            st.session_state.messages.append({"role": "assistant", "content": refusal, "skip_history": True, "status": "refused"})
            return {"outcome": f"refused_{decision.reason}", "guard": guard_fields(decision)}
        status.update(label="Thinking…")
        kb = knowledge_base()
        if store.is_empty(kb):
            status.update(label="Knowledge base empty", state="error")
            st.error(EMPTY_KB)
            st.session_state.messages[-1].update(skip_history=True, status="error")  # keep it out of the agent's history
            st.session_state.messages.append({"role": "assistant", "content": EMPTY_KB, "skip_history": True, "error": True,
                                              "status": "error"})
            knowledge_base.clear()  # reopen the store on the next question, after ingest has run
            bm25_index.clear()
            return {"outcome": "error", "error_type": "EmptyKnowledgeBase", "guard": guard_fields(decision)}
        settings = config.get_settings()
        options = RetrievalOptions(
            multi_query=multi_query, use_filters=use_filters, hybrid=hybrid, grade=grade, k=k,
            min_score=settings.retrieval_min_score, min_grade=settings.retrieval_min_grade,
        )
        context = RagContext(
            kb=kb, bm25=current_bm25(), options=options,
            rewrite=rewriter() if multi_query else None, grade=grader() if grade else None,
            user_message=question,
        )
        results = []
        tools = []
        fallback_notes = []  # shown while streaming, stored apart from the answer (it is not the model's own words)
        stopped = []  # set when the agent hit its step limit, so the log does not call the turn answered
        trace = observability.PromptTrace()  # for the prompt inspector; stored with the message, never logged

        def text_stream():
            models = config.answer_models_with_fallback(settings, answer_model)  # #55: a withdrawn model falls back
            for event in copilot.stream_with_fallback(
                lambda name: agent(name, max_searches), models, history, validation.delimit_paste(question), context, callbacks=[observability.UsageCallback(usage), trace]
            ):
                if event.kind == "fallback":
                    status.update(label=f"Answer model unavailable, using {event.tool}…")
                    fallback_notes.append(event.text)
                    yield event.text
                elif event.kind == "tool_start":
                    status.update(label=f"Running {event.tool}…")
                elif event.kind == "tool_result":
                    tools.append({"tool": event.tool, "artifact": event.artifact, "duration_s": event.duration_s,
                                  "content": event.content, "ok": event.ok})
                    if isinstance(event.artifact, RetrievalResult):
                        results.append(event.artifact)
                elif event.kind in ("text", "stopped"):
                    if event.kind == "stopped":
                        stopped.append(True)
                    yield event.text

        try:
            reply = st.write_stream(text_stream())
        except Exception as error:  # every provider or agent failure becomes a friendly message, never a traceback
            status.update(label="Failed", state="error")
            text = friendly_error(error)
            st.error(text)
            st.session_state.messages[-1].update(skip_history=True, status="error")
            if show_inspector and trace.calls:
                render_prompt_inspector(trace.calls)
            st.session_state.messages.append({"role": "assistant", "content": text, "skip_history": True, "error": True,
                                              "status": "error", "trace": trace.calls})
            return {"outcome": "error", "error_type": type(error).__name__, "guard": guard_fields(decision),
                    "tools": tool_log(tools)}
        # Parallel searches finish in any order; show them in citation order.
        results.sort(key=lambda r: r.first_citation)
        status.update(label=f"Done · {len(tools)} tool call{'' if len(tools) == 1 else 's'}", state="complete")
        render_tool_cards(tools)
        render_rag_steps(results)
        render_sources(results)
        st.caption(usage_text(usage))
        if show_inspector:
            render_prompt_inspector(trace.calls)
    note = "".join(fallback_notes)
    if note and isinstance(reply, str) and reply.startswith(note):
        reply = reply[len(note):]  # the agent's history gets the answer only (final review 7.10)
    st.session_state.messages.append({"role": "assistant", "content": reply, "results": results, "tools": tools, "usage": usage,
                                      "trace": trace.calls, **({"fallback_note": note.strip()} if note else {})})
    return {"outcome": "stopped" if stopped else "answered", "guard": guard_fields(decision), "tools": tool_log(tools)}


def tool_log(tools) -> list[dict]:
    return [{"tool": t["tool"], "duration_s": t["duration_s"], "ok": t["ok"]} for t in tools]


if "limiter" not in st.session_state:
    st.session_state.limiter = validation.RateLimiter()
if "session_id" not in st.session_state:
    st.session_state.session_id = uuid.uuid4().hex[:12]

welcome = st.empty()
if not st.session_state.messages and "pending_example" not in st.session_state:
    with welcome.container():
        with st.chat_message("assistant"):
            st.markdown("Hi! I am the MaKo Copilot. Ask me about GPKE, WiM and MaBiS processes and deadlines, "
                        "check a MaLo-ID, or paste an EDIFACT message. Try one of these to get started:")
        columns = st.columns(3)
        for i, (label, _) in enumerate(examples.EXAMPLES):
            columns[i % 3].button(label, key=f"welcome_example_{i}", width="stretch", on_click=choose_example, args=(i,))

raw = st.chat_input(
    "Ask about MaKo processes, deadlines or messages…", submit_mode="disable", max_chars=validation.MAX_EDIFACT_CHARS
) or st.session_state.pop("pending_example", None)  # an example takes the same path as typed input
if raw:
    welcome.empty()  # a typed first question replaces the welcome grid
started = time.perf_counter()
checked = validation.check_input(raw) if raw else None
if checked and not checked.ok and checked.reason != "empty":
    st.warning(checked.reason)
    log("rejected_input", started, message_chars=len(checked.text), is_edifact=checked.is_edifact)
elif checked and checked.ok:
    wait = st.session_state.limiter.allow()
    if wait is not None:
        st.warning(f"Too many messages: please wait {wait:.0f} seconds (limit: 20 per 5 minutes).")
        log("rate_limited", started, message_chars=len(checked.text), is_edifact=checked.is_edifact)
    else:
        run_turn(checked.text, checked.is_edifact, started)

if st.session_state.messages:  # an empty chat shows the examples as a grid in the main area instead
    with examples_box:
        st.subheader("Try an example")
        for i, (label, _) in enumerate(examples.EXAMPLES):
            st.button(label, key=f"example_{i}", width="stretch", on_click=choose_example, args=(i,))
render_usage_box()
