"""The real agent picks the right domain tool. Run with: uv run pytest -m live"""

from pathlib import Path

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
DEMO = Path(__file__).parent.parent.parent / "data" / "demo"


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
        return text, [e for e in events if e.kind == "tool_result"]

    return run


def test_id_question_uses_validate_id(turn):
    text, calls = turn("Ist 41373559242 eine gültige MaLo-ID?")
    assert "validate_id" in [c.tool for c in calls]
    assert "1" in text  # names the expected check digit


def test_deadline_question_uses_calc_deadline(turn):
    text, calls = turn("Bis wann muss ein neuer Messstellenbetreiber die Anmeldung beim NB einreichen, wenn der Wechsel zum 01.12.2026 gelten soll?")
    used = [c for c in calls if c.tool == "calc_deadline"]
    assert used and used[0].artifact.output["latest"] == "2026-11-09"
    assert "09.11.2026" in text


def test_pasted_aperak_is_explained_with_the_ahb(turn):
    message = (DEMO / "aperak_z29_ablehnung.edi").read_text(encoding="utf-8")
    text, calls = turn(f"Warum wurde meine Nachricht abgelehnt?\n\n{message}")
    tools = [c.tool for c in calls]
    assert "explain_edifact" in tools and "search_kb" in tools
    assert "Z29" in text


def test_uncovered_deadline_is_not_guessed(turn):
    text, calls = turn("Welche Anmeldefrist gilt für eine EEG-Marktlokation in der Direktvermarktung?")
    assert not [c for c in calls if c.tool == "calc_deadline" and c.artifact.ok]
