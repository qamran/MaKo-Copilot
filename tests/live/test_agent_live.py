"""End-to-end agent checks on the real knowledge base. Run with: uv run pytest -m live"""

import re

import pytest

from src import config, llm
from src.agent import build_agent, stream_turn
from src.rag.bm25 import BM25Index
from src.rag.grading import make_grader
from src.rag.query_translation import make_rewriter
from src.rag.retriever import RetrievalOptions
from src.rag.search_tool import RagContext
from src.rag.store import open_store

pytestmark = pytest.mark.live
GERMAN = {"der", "die", "das", "und", "ist", "nicht", "wird", "eine", "beim", "muss"}
ENGLISH = {"the", "and", "is", "not", "must", "a", "of", "to", "be", "by"}


@pytest.fixture(scope="module")
def turn():
    s = config.get_settings()
    ctx = RagContext(
        kb=open_store(s), bm25=BM25Index.load(s.vectorstore_dir / "chunks.jsonl"),
        options=RetrievalOptions(min_score=s.retrieval_min_score, min_grade=s.retrieval_min_grade),
        rewrite=make_rewriter(llm.get_chat_model("helper")), grade=make_grader(llm.get_decision_model()),
    )
    agent = build_agent(llm.get_chat_model("answer"))

    def run(question):
        events = list(stream_turn(agent, [], question, ctx))
        text = "".join(e.text for e in events if e.kind in ("text", "stopped"))
        results = [e.artifact for e in events if e.kind == "tool_result"]
        return text, results

    return run


def words(text):
    return set(re.findall(r"[a-zäöüß]+", text.lower()))


def test_german_question_gets_cited_german_answer(turn):
    text, results = turn("Bis wann muss die Anmeldung zum Lieferbeginn beim Netzbetreiber eingehen?")
    assert results, "the agent must call search_kb"
    assert re.search(r"\[\d+\]", text)
    assert len(words(text) & GERMAN) > len(words(text) & ENGLISH)


def test_english_question_gets_english_answer(turn):
    text, _ = turn("What does APERAK error code Z29 mean?")
    assert len(words(text) & ENGLISH) > len(words(text) & GERMAN)
    assert "Z29" in text


def test_agent_fills_a_filter_for_a_named_message_type(turn):
    _, results = turn("Welche Fehlercodes kennt die APERAK?")
    assert any(r.steps.filters.get("message_type") == "APERAK" or r.steps.filters.get("doc_type") for r in results)
