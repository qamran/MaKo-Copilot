"""MaKo Copilot — Streamlit UI. UI only: logic lives in src/."""

import streamlit as st
from pydantic import ValidationError

from src import config, llm
from src.rag import answer, retriever, store

st.set_page_config(page_title="MaKo Copilot", page_icon="⚡")

try:
    config.get_settings()
except ValidationError:
    st.error("OPENROUTER_API_KEY is missing or empty. Copy `.env.example` to `.env`, set your OpenRouter key, and restart the app.")
    st.stop()


@st.cache_resource
def knowledge_base():
    return store.open_store(config.get_settings())


@st.cache_resource
def answer_model():
    return llm.get_chat_model("answer")


def render_sources(chunks) -> None:
    with st.expander(f"Fundstellen ({len(chunks)})"):
        if not chunks:
            st.markdown("No matching passages in the knowledge base.")
        for n, c in enumerate(chunks, start=1):
            m = c.metadata
            st.markdown(f"**[{n}] {m.get('title', '?')}** · {m.get('section', '')} · p. {m.get('page', '?')} · score {c.score:.2f}")
            st.caption(c.text[:800])


st.title("MaKo Copilot")
st.caption("Operational help for German market communication. Not legal advice.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
        if message.get("sources") is not None:
            render_sources(message["sources"])

question = st.chat_input("Ask about MaKo processes, deadlines or messages…")
if question and question.strip():
    question = question.strip()
    st.session_state.messages.append({"role": "user", "content": question, "sources": None})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        kb = knowledge_base()
        if store.is_empty(kb):
            st.error("The knowledge base is empty. Build it first with `uv run python -m src.rag.ingest`.")
            knowledge_base.clear()  # reopen the store on the next question, after ingest has run
            st.stop()
        settings = config.get_settings()
        with st.status("Searching the knowledge base…") as status:
            chunks = retriever.retrieve(question, kb, k=settings.retrieval_k, min_score=settings.retrieval_min_score)
            status.update(label=f"Found {len(chunks)} passages", state="complete")
        reply = st.write_stream(answer.iter_text(answer_model().stream(answer.build_messages(question, chunks))))
        render_sources(chunks)
    st.session_state.messages.append({"role": "assistant", "content": reply, "sources": chunks})
