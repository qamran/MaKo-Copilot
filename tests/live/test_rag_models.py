"""Real helper-model and Jev calls. Run with: uv run pytest -m live"""

import pytest

from src import llm
from src.rag.grading import make_grader
from src.rag.query_translation import make_rewriter
from src.rag.retriever import ScoredChunk

pytestmark = pytest.mark.live


def test_rewrites_keep_codes_and_expand_abbreviations():
    queries = make_rewriter(llm.get_chat_model("helper"))("Was bedeutet Z29 in der APERAK zur Anmeldung beim NB?")
    assert 1 <= len(queries) <= 3
    assert any("Z29" in q for q in queries)
    assert any("Netzbetreiber" in q for q in queries)


def test_jev_grades_the_relevant_passage_highest():
    passages = [
        ScoredChunk("APERAK AHB 1.1 › Fehlercodes\n\nZ29 Erforderliche Angabe für diesen Anwendungsfall fehlt.", {}, 0.8),
        ScoredChunk("MaBiS › Zeitreihen\n\nDie LF-SZR umfasst die Energiemengen aller Marktlokationen.", {}, 0.8),
    ]
    relevant, unrelated = make_grader(llm.get_decision_model())("Was bedeutet der APERAK-Fehlercode Z29?", passages)
    assert relevant >= 2.0
    assert unrelated < 1.0
