"""MaKo Copilot — Streamlit UI. UI only: logic lives in src/."""

import streamlit as st
from pydantic import ValidationError

from src import agent as copilot
from src import config, llm
from src.rag import bm25 as keyword
from src.rag import grading, query_translation, store
from src.rag.retriever import RetrievalOptions
from src.rag.search_tool import RagContext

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
def agent():
    return copilot.build_agent(llm.get_chat_model("answer"))


@st.cache_resource
def rewriter():
    return query_translation.make_rewriter(llm.get_chat_model("helper"))


@st.cache_resource
def grader():
    return grading.make_grader(llm.get_decision_model())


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
                lines.append(f"Jev grades: {', '.join(f'{g:.2f}' for g in s.grades.values())} · dropped: {s.dropped_by_grade}")
            for label, error in (("query rewriting", s.rewrite_error), ("grading", s.grading_error)):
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


with st.sidebar:
    st.subheader("Retrieval")
    multi_query = st.toggle("Query rewriting (multi-query)", value=True, key="multi_query")
    use_filters = st.toggle("Metadata filters", value=True, key="use_filters")
    hybrid = st.toggle("Hybrid search (BM25 + vector)", value=True, key="hybrid")
    grade = st.toggle("Relevance grading (Jev)", value=True, key="grade")
    k = st.slider("Passages per search", min_value=3, max_value=12, value=6, key="k")

st.title("MaKo Copilot")
st.caption("Operational help for German market communication. Not legal advice.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("results") is not None:
            render_rag_steps(message["results"])
            render_sources(message["results"])

question = st.chat_input("Ask about MaKo processes, deadlines or messages…", submit_mode="disable")
if question and question.strip():
    question = question.strip()
    history = [(m["role"], m["content"]) for m in st.session_state.messages]
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        kb = knowledge_base()
        if store.is_empty(kb):
            st.error("The knowledge base is empty. Build it first with `uv run python -m src.rag.ingest`.")
            knowledge_base.clear()  # reopen the store on the next question, after ingest has run
            bm25_index.clear()
            st.stop()
        settings = config.get_settings()
        options = RetrievalOptions(
            multi_query=multi_query, use_filters=use_filters, hybrid=hybrid, grade=grade, k=k,
            min_score=settings.retrieval_min_score, min_grade=settings.retrieval_min_grade,
        )
        context = RagContext(
            kb=kb, bm25=current_bm25(), options=options,
            rewrite=rewriter() if multi_query else None, grade=grader() if grade else None,
        )
        results = []
        status = st.status("Thinking…", expanded=False)

        def text_stream():
            for event in copilot.stream_turn(agent(), history, question, context):
                if event.kind == "tool_start":
                    status.update(label="Searching the knowledge base…")
                elif event.kind == "tool_result" and event.artifact is not None:
                    results.append(event.artifact)
                elif event.kind in ("text", "stopped"):
                    yield event.text

        reply = st.write_stream(text_stream())
        # Parallel searches finish in any order; show them in citation order.
        results.sort(key=lambda r: r.first_citation)
        status.update(label=f"Searched {len(results)}×", state="complete")
        render_rag_steps(results)
        render_sources(results)
    st.session_state.messages.append({"role": "assistant", "content": reply, "results": results})
