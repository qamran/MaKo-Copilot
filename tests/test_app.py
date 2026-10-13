import pytest
import streamlit as st
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from streamlit.testing.v1 import AppTest

from src import llm


@pytest.fixture
def fake_answer_model(api_key_env, monkeypatch):
    st.cache_resource.clear()
    fake = GenericFakeChatModel(messages=iter([AIMessage(content="Hallo aus dem Test")]))
    monkeypatch.setattr(llm, "get_chat_model", lambda role, settings=None: fake)
    yield fake
    st.cache_resource.clear()


def test_chat_streams_reply(fake_answer_model):
    at = AppTest.from_file("../app.py", default_timeout=30).run()
    at.chat_input[0].set_value("Hallo").run()
    assert not at.exception
    assert at.chat_message[0].markdown[0].value == "Hallo"
    assert at.chat_message[1].markdown[0].value == "Hallo aus dem Test"


def test_whitespace_question_is_ignored(fake_answer_model):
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
