import pytest

from src.rag.grading import RUBRIC, make_grader
from src.rag.retriever import ScoredChunk
from tests.fakes import FakeClassifier


def chunks(*texts):
    return [ScoredChunk(t, {"chunk_id": f"c{i}"}, 0.8) for i, t in enumerate(texts)]


def test_one_score_question_per_passage_in_one_request():
    classifier = FakeClassifier({"p0": 2.9, "p1": 0.3})
    grades = make_grader(classifier)("Was bedeutet Z29?", chunks("Z29 fehlt", "Zeitreihen"))
    assert grades == [2.9, 0.3]
    (request,) = classifier.requests
    assert "Was bedeutet Z29?" in request["state"]
    assert set(request["questions"]) == {"p0", "p1"}
    assert "Z29 fehlt" in request["questions"]["p0"].instructions
    assert request["questions"]["p0"].criteria == RUBRIC


def test_rubric_runs_from_unrelated_to_direct_answer():
    assert len(RUBRIC) == 4
    assert "unrelated" in RUBRIC[0].lower() and "directly" in RUBRIC[3].lower()


def test_more_than_32_passages_is_refused():
    with pytest.raises(ValueError, match="32"):
        make_grader(FakeClassifier({}))("q", chunks(*["t"] * 33))


def test_retriever_pool_limit_matches_jev_limit():
    from src.rag.grading import MAX_PASSAGES
    from src.rag.retriever import MAX_POOL

    assert MAX_POOL == MAX_PASSAGES
