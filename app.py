"""MaKo Copilot — Streamlit UI. UI only: logic lives in src/."""

import streamlit as st
from pydantic import ValidationError

from src import config, llm

st.set_page_config(page_title="MaKo Copilot", page_icon="⚡")

try:
    config.get_settings()
except ValidationError:
    st.error("OPENROUTER_API_KEY is missing or empty. Copy `.env.example` to `.env`, set your OpenRouter key, and restart the app.")
    st.stop()


@st.cache_resource
def answer_model():
    return llm.get_chat_model("answer")


st.title("MaKo Copilot")
st.caption("Operational help for German market communication. Not legal advice.")

if "messages" not in st.session_state:
    st.session_state.messages = []

for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])

question = st.chat_input("Ask about MaKo processes, deadlines or messages…")
if question and question.strip():
    question = question.strip()
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        history = [(m["role"], m["content"]) for m in st.session_state.messages]
        reply = st.write_stream(chunk.content for chunk in answer_model().stream(history))
    st.session_state.messages.append({"role": "assistant", "content": reply})
