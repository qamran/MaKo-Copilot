from eval.collect import collect, load_golden, sample_from_events
from src.agent import TurnEvent
from src.rag.retriever import RetrievalResult, RetrievalSteps, ScoredChunk
from src.tools.common import ToolRecord

ITEM = {"id": "q1", "language": "de", "question": "Frist?", "reference": "Der 5. Werktag.", "source": "WiM", "verified_in": "x"}


def result(first, *texts):
    return RetrievalResult([ScoredChunk(t, {"title": "WiM"}, 0.8) for t in texts], RetrievalSteps(queries=["q"], filters={}),
                           first_citation=first)


def test_sample_carries_the_passages_in_citation_order_and_the_tools():
    events = [
        TurnEvent("tool_result", tool="search_kb", artifact=result(3, "Passage C")),
        TurnEvent("tool_result", tool="search_kb", artifact=result(1, "Passage A", "Passage B")),
        TurnEvent("tool_result", tool="validate_id", artifact=ToolRecord("validate_id", {"id": "1"}, {"valid": True})),
        TurnEvent("text", text="Spätestens am 5. Werktag [1]."),
    ]
    sample = sample_from_events(ITEM, events)
    assert sample["user_input"] == "Frist?" and sample["reference"] == "Der 5. Werktag."
    assert sample["response"] == "Spätestens am 5. Werktag [1]."
    assert sample["retrieved_contexts"] == ["Passage A", "Passage B", "Passage C"]
    assert sample["tools"] == ["search_kb", "search_kb", "validate_id"]
    assert sample["searched"] is True and sample["is_refusal"] is False


def test_a_turn_without_search_is_marked():
    sample = sample_from_events(ITEM, [TurnEvent("text", text="Das deckt das Tool nicht ab.")])
    assert sample["searched"] is False and sample["retrieved_contexts"] == []


def test_an_uncited_not_covered_answer_is_a_refusal():
    events = [TurnEvent("tool_result", tool="search_kb", artifact=result(1, "X")),
              TurnEvent("text", text="Die Passagen beantworten diese Frage nicht.")]
    assert sample_from_events(ITEM, events)["is_refusal"] is True
    english = [TurnEvent("text", text="The passages do not cover this question.")]
    assert sample_from_events(ITEM, english)["is_refusal"] is True


def test_collect_runs_every_item_in_a_fresh_turn():
    asked = []

    def run(question):
        asked.append(question)
        return [TurnEvent("text", text="Antwort [1].")]

    items = [ITEM, {**ITEM, "id": "q2", "question": "Zweite?"}]
    samples = collect(items, run)
    assert asked == ["Frist?", "Zweite?"] and [s["id"] for s in samples] == ["q1", "q2"]


def test_the_real_golden_file_loads():
    assert len(load_golden()) >= 15


def test_contexts_are_deduplicated_across_searches():
    events = [TurnEvent("tool_result", tool="search_kb", artifact=result(1, "Passage A", "Passage B")),
              TurnEvent("tool_result", tool="search_kb", artifact=result(3, "Passage B", "Passage C")),
              TurnEvent("text", text="Antwort [1].")]
    assert sample_from_events(ITEM, events)["retrieved_contexts"] == ["Passage A", "Passage B", "Passage C"]


def test_sample_records_each_search_queries():
    first = result(1, "Passage A")
    first.steps.queries = ["Frist?", "Frist Werktag"]
    events = [TurnEvent("tool_result", tool="search_kb", artifact=first), TurnEvent("text", text="Antwort [1].")]
    assert sample_from_events(ITEM, events)["searches"] == [["Frist?", "Frist Werktag"]]
    assert sample_from_events(ITEM, [TurnEvent("text", text="Hallo.")])["searches"] == []
