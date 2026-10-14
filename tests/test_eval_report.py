import math

import pytest

from eval.report import METRICS, aggregate, public_rows, render_markdown

PASSAGE = "Spätester Übermittlungstag ist der 5. Werktag nach dem Übermittlungstag (licensed passage)"


def rows():
    return [
        {"id": "a", "language": "de", "user_input": "Frage A?", "response": "Antwort A [1].", "retrieved_contexts": [PASSAGE],
         "searched": True, "is_refusal": False,
         "faithfulness": 1.0, "answer_relevancy": 0.8, "context_precision": 0.5, "context_recall": 1.0, "errors": {}},
        {"id": "b", "language": "de", "user_input": "Frage B?", "response": "Antwort B.", "retrieved_contexts": [PASSAGE],
         "searched": True, "is_refusal": True,
         "faithfulness": 0.5, "answer_relevancy": None, "context_precision": 1.0, "context_recall": math.nan,
         "errors": {"context_recall": "TimeoutError"}},
        {"id": "c", "language": "en", "user_input": "Question C?", "response": "Answer C [1].", "retrieved_contexts": [],
         "searched": False, "is_refusal": False,
         "faithfulness": 0.0, "answer_relevancy": 0.9, "context_precision": None, "context_recall": None, "errors": {}},
    ]


def test_aggregate_ignores_missing_values_and_splits_by_language():
    summary = aggregate(rows())
    assert summary["all"]["faithfulness"] == {"mean": pytest.approx(0.5), "n": 3, "missing": 0}
    assert summary["all"]["answer_relevancy"] == {"mean": pytest.approx(0.85), "n": 2, "missing": 1}
    assert summary["all"]["context_recall"]["n"] == 1 and summary["all"]["context_recall"]["missing"] == 2
    assert summary["de"]["context_precision"]["mean"] == pytest.approx(0.75)
    assert summary["en"]["faithfulness"]["n"] == 1
    assert set(summary["all"]) == set(METRICS)


def test_public_rows_keep_scores_and_flags_but_no_text():
    public = public_rows(rows())
    assert set(public[0]) == {"id", "language", "searched", "is_refusal", "errors", *METRICS}
    assert public[1]["context_recall"] is None  # NaN becomes null in JSON
    assert public[1]["errors"] == {"context_recall": "TimeoutError"}


def test_markdown_has_the_tables_and_no_passage_or_answer_text():
    md = render_markdown(rows(), {"run_id": "r1", "judge_model": "anthropic/claude-sonnet-5.5", "answer_model": "openai/gpt-6-luna",
                                  "k": 6, "judge_cost_usd": 0.42}, aggregate(rows()))
    assert "| Faithfulness |" in md and "| a | de |" in md
    assert "anthropic/claude-sonnet-5.5" in md and "$0.42" in md
    assert "licensed passage" not in md and "Antwort A" not in md
    assert "–" in md  # missing values are shown as a dash, not as 0


def test_leak_check_stops_any_passage_or_answer_run_from_being_written():
    from eval.report import assert_no_passage_text

    samples = rows()
    assert_no_passage_text("| a | de | 1.00 |", samples)  # scores only: fine
    with pytest.raises(AssertionError, match="a:"):
        assert_no_passage_text("note: " + PASSAGE[10:60], samples)
