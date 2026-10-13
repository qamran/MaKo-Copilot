import pytest
import streamlit as st
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from streamlit.testing.v1 import AppTest

from src import llm
from src.rag import grading, query_translation, store
from tests.fakes import KeywordEmbeddings, ScriptedChatModel

CHUNK = Document(
    page_content="GPKE Teil 2 › Fristen\n\nAnmeldung Lieferbeginn Frist Werktag",
    metadata={"title": "GPKE Teil 2", "section": "Fristen", "page": 12, "chunk_id": "g:00000", "file": "gpke-teil2.pdf"},
)


def search_then_answer():
    return ScriptedChatModel(
        responses=[
            AIMessage(content="", tool_calls=[{"name": "search_kb", "args": {"query": "Anmeldung Frist", "doc_type": "festlegung"}, "id": "1"}]),
            AIMessage(content="Die Anmeldung muss rechtzeitig eingehen [1]."),
        ]
    )


@pytest.fixture
def app_env(api_key_env, monkeypatch, tmp_path):
    st.cache_resource.clear()
    kb = store.open_store(embeddings=KeywordEmbeddings(), persist_dir=tmp_path / "kb")
    monkeypatch.setattr(store, "open_store", lambda settings=None, embeddings=None, persist_dir=None: kb)
    monkeypatch.setattr(llm, "get_chat_model", lambda role, settings=None: search_then_answer())
    monkeypatch.setattr(llm, "get_decision_model", lambda settings=None: object())
    monkeypatch.setattr(query_translation, "make_rewriter", lambda model: (lambda q: ["Anmeldung Frist Werktag"]))
    monkeypatch.setattr(grading, "make_grader", lambda classifier: (lambda q, chunks: [2.8] * len(chunks)))
    monkeypatch.setenv("VECTORSTORE_DIR", str(tmp_path / "vs"))  # no chunks.jsonl there: BM25 is empty
    monkeypatch.setenv("RETRIEVAL_MIN_SCORE", "0.3")  # KeywordEmbeddings scores, not the calibrated e5 band
    yield kb
    st.cache_resource.clear()


def ask(question):
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.chat_input[0].set_value(question).run()
    return at


def expander(at, prefix):
    (found,) = [e for e in at.chat_message[1].expander if e.label.startswith(prefix)]
    return found


def test_answer_shows_rag_steps_and_fundstellen(app_env):
    app_env.add_documents([CHUNK], ids=["g:00000"])
    at = ask("Frist für die Anmeldung zum Lieferbeginn?")

    assert not at.exception
    assert "Die Anmeldung muss rechtzeitig eingehen [1]." in at.chat_message[1].markdown[0].value
    steps = " ".join(m.value for m in expander(at, "RAG steps").markdown)
    assert "Anmeldung Frist Werktag" in steps  # the rewrite
    assert "doc_type" in steps  # the filter the agent filled
    assert expander(at, "Fundstellen").label == "Fundstellen (1)"


def test_sidebar_toggles_reach_the_search(app_env):
    app_env.add_documents([CHUNK], ids=["g:00000"])
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.sidebar.toggle(key="multi_query").set_value(False).run()
    at.sidebar.toggle(key="hybrid").set_value(False).run()
    at.chat_input[0].set_value("Frist?").run()

    steps = " ".join(m.value for m in expander(at, "RAG steps").markdown)
    assert "Anmeldung Frist Werktag" not in steps
    assert "BM25: off" in steps


def test_empty_knowledge_base_shows_friendly_error(app_env):
    at = ask("Was ist eine MaLo?")
    assert not at.exception
    assert "src.rag.ingest" in at.error[0].value


def test_whitespace_question_is_ignored(app_env):
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.chat_input[0].set_value("   ").run()
    assert not at.exception
    assert len(at.chat_message) == 0


def test_missing_key_shows_friendly_error(monkeypatch):
    from src.config import get_settings

    st.cache_resource.clear()
    get_settings.cache_clear()
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    get_settings.cache_clear()
    assert not at.exception
    assert "OPENROUTER_API_KEY" in at.error[0].value


def test_knowledge_base_is_reopened_after_the_empty_message(app_env, monkeypatch):
    """After 'run ingest first', the next question must not reuse the stale empty store."""
    opened = []

    def open_store(settings=None, embeddings=None, persist_dir=None):
        opened.append(1)
        return app_env

    monkeypatch.setattr(store, "open_store", open_store)
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.chat_input[0].set_value("Frist?").run()
    assert "src.rag.ingest" in at.error[0].value

    app_env.add_documents([CHUNK], ids=["g:00000"])
    at.chat_input[0].set_value("Frist?").run()

    assert not at.exception
    assert len(opened) == 2
