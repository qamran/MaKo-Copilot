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
    assert set(public[0]) == {"id", "language", "searched", "is_refusal", "no_passages", "extra_tools", "errors", *METRICS}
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


@pytest.mark.parametrize("disclaimer", [
    "Dies ist allgemeine operative Hilfe, keine Rechtsberatung; maßgeblich ist das zitierte PDF.",
    "Das ist operative Unterstützung, keine Rechtsberatung; maßgeblich ist das zitierte PDF.",
    "This is operational help, not legal advice; the cited PDF is binding.",
    "— Operative Hilfe, keine Rechtsberatung; maßgeblich ist das zitierte PDF.",
])
def test_the_mandatory_disclaimer_is_not_judged_as_an_unsupported_claim(disclaimer):
    """The agent prompt makes every answer end with it; faithfulness would count it as claims the passages lack."""
    from eval.report import strip_disclaimer

    answer = "Spätestens am 5. Werktag nach dem Übermittlungstag. [8]"
    assert strip_disclaimer(f"{answer}\n\n{disclaimer}") == answer
    assert strip_disclaimer(f"{answer} {disclaimer}") == answer  # same paragraph


def test_an_answer_without_disclaimer_is_unchanged():
    from eval.report import strip_disclaimer

    text = "Die Rechtslage ist klar: spätestens am 5. Werktag. [1]"
    assert strip_disclaimer(text) == text


def test_answers_that_also_used_a_tool_are_flagged():
    """Tool results are not RAGAs contexts, so faithfulness can understate such answers; the report says so."""
    data = rows()
    data[0]["tools"] = ["search_kb", "calc_deadline", "search_kb"]
    assert public_rows(data)[0]["extra_tools"] == ["calc_deadline"]
    md = render_markdown(data, {"run_id": "r"}, aggregate(data))
    assert "also used calc_deadline" in md


def test_duplicate_passages_from_several_searches_count_once():
    """RAGAs review I2: repeated passages distorted context precision's ranking."""
    from eval.report import dedupe

    assert dedupe(["A", "B", "A", "C", "B"]) == ["A", "B", "C"]


def test_expected_judge_calls_follow_the_research_formula():
    """RAGAs review I1: the metered cost was a warm-cache number; the report states the expected calls too."""
    from eval.report import expected_judge_calls

    samples = [
        {"retrieved_contexts": ["a", "b", "c"], "is_refusal": False},  # 2 + 3 + 3 + 1
        {"retrieved_contexts": ["a"], "is_refusal": True},              # 2 + 0 + 1 + 1
        {"retrieved_contexts": [], "is_refusal": False},                # 0 + 3 + 0 + 0
    ]
    assert expected_judge_calls(samples) == 9 + 4 + 3 + 5  # + 5 one-off German adaptation calls


def test_searched_but_no_passages_is_labelled():
    data = rows()
    data[2]["searched"] = True  # searched, but grading dropped every passage
    md = render_markdown(data, {"run_id": "r"}, aggregate(data))
    assert "no passages" in md


def test_leak_check_finds_short_copied_runs_and_escaped_json():
    """RAGAs review minor: a 20-character stride only caught runs of 60+ characters."""
    import json

    from eval.report import assert_no_passage_text

    samples = [{"id": "x", "retrieved_contexts": ['Die Frist "beginnt" am Tag nach dem Übermittlungstag der Nachricht X'],
                "response": ""}]
    copied = samples[0]["retrieved_contexts"][0][3:44]  # 41 characters, not aligned to any 20-character step
    with pytest.raises(AssertionError):
        assert_no_passage_text("note: " + copied, samples)
    with pytest.raises(AssertionError):  # quotes escaped by json.dumps must not hide the match
        assert_no_passage_text(json.dumps({"n": samples[0]["retrieved_contexts"][0]}), samples)


def test_report_states_the_cold_run_cost_next_to_the_metered_one():
    md = render_markdown(rows(), {"run_id": "r", "judge_cost_usd": 1.39, "judge_cost_cold_estimate_usd": 2.07,
                                  "judge_calls": 150, "judge_calls_expected_cold": 223}, aggregate(rows()))
    assert "$1.39" in md and "cold run ≈ $2.07" in md and "150 of ~223 calls" in md
