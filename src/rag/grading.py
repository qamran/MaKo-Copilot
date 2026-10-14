"""Relevance grading with the Jev decision model: one Score question per passage, one request."""

from collections.abc import Callable

from langchain_typesafe import Score

from src.observability import record_classifier
from src.rag.retriever import ScoredChunk

RUBRIC = [
    "The passage is unrelated to the question.",
    "The passage is on the same topic but does not help answer the question.",
    "The passage contains part of the answer.",
    "The passage answers the question directly.",
]
MAX_PASSAGES = 32  # Jev answers at most 32 questions per request


def make_grader(classifier) -> Callable[[str, list[ScoredChunk]], list[float]]:
    def grade(question: str, chunks: list[ScoredChunk]) -> list[float]:
        if len(chunks) > MAX_PASSAGES:
            raise ValueError(f"at most {MAX_PASSAGES} passages per grading request, got {len(chunks)}")
        questions = {
            f"p{i}": Score(
                instructions=f"How well does this passage help answer the user's question?\n\nPassage:\n{c.text}",
                criteria=RUBRIC,
            )
            for i, c in enumerate(chunks)
        }
        response = classifier.invoke({"state": f"User question: {question}", "questions": questions})
        record_classifier(response)
        # Score.score is an expected value on the rubric index (0–3); compare against bands only.
        return [float(response.scores[f"p{i}"].score) for i in range(len(chunks))]

    return grade
