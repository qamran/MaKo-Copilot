import pytest
import streamlit as st
from langchain_core.documents import Document
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from streamlit.testing.v1 import AppTest

from src import llm
from src.rag import store
from tests.fakes import KeywordEmbeddings


@pytest.fixture
def app_env(api_key_env, monkeypatch, tmp_path):
    st.cache_resource.clear()
    fake = GenericFakeChatModel(messages=iter([AIMessage(content="Die Anmeldung muss rechtzeitig eingehen [1].")]))
    monkeypatch.setattr(llm, "get_chat_model", lambda role, settings=None: fake)
    kb = store.open_store(embeddings=KeywordEmbeddings(), persist_dir=tmp_path / "kb")
    monkeypatch.setattr(store, "open_store", lambda settings=None, embeddings=None, persist_dir=None: kb)
    yield kb
    st.cache_resource.clear()


def test_answer_shows_fundstellen(app_env):
    app_env.add_documents(
        [Document(page_content="GPKE Teil 2 › Fristen\n\nAnmeldung Lieferbeginn Frist Werktag",
                  metadata={"title": "GPKE Teil 2", "section": "Fristen", "page": 12, "chunk_id": "g:00000"})]
    )
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.chat_input[0].set_value("Frist für die Anmeldung zum Lieferbeginn?").run()

    assert not at.exception
    assert at.chat_message[1].markdown[0].value == "Die Anmeldung muss rechtzeitig eingehen [1]."
    # st.status also renders as an expander, so pick the Fundstellen panel by its label.
    (sources,) = [e for e in at.chat_message[1].expander if e.label.startswith("Fundstellen")]
    assert sources.label == "Fundstellen (1)"
    assert "GPKE Teil 2" in sources.markdown[0].value


def test_empty_knowledge_base_shows_friendly_error(app_env):
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.chat_input[0].set_value("Was ist eine MaLo?").run()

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
    monkeypatch.setenv("OPENROUTER_API_KEY", "")  # the environment wins over .env
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    get_settings.cache_clear()
    assert not at.exception
    assert "OPENROUTER_API_KEY" in at.error[0].value
    assert len(at.chat_input) == 0


def test_knowledge_base_is_reopened_after_the_empty_message(api_key_env, monkeypatch, tmp_path):
    """After 'run ingest first', the next question must not reuse the stale empty store."""
    st.cache_resource.clear()
    fake = GenericFakeChatModel(messages=iter([AIMessage(content="Antwort [1].")]))
    monkeypatch.setattr(llm, "get_chat_model", lambda role, settings=None: fake)
    kb = store.open_store(embeddings=KeywordEmbeddings(), persist_dir=tmp_path / "kb")
    opened = []

    def open_store(settings=None, embeddings=None, persist_dir=None):
        opened.append(1)
        return kb

    monkeypatch.setattr(store, "open_store", open_store)
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.chat_input[0].set_value("Was ist eine MaLo?").run()
    assert "src.rag.ingest" in at.error[0].value

    kb.add_documents([Document(page_content="MaLo Marktlokation", metadata={"title": "T", "section": "", "page": 1, "chunk_id": "t:00000"})])
    at.chat_input[0].set_value("Was ist eine MaLo?").run()

    assert not at.exception
    assert len(opened) == 2
    st.cache_resource.clear()
