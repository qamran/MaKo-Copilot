from langchain_core.messages import AIMessage

from src.agent import AGENT_PROMPT, build_agent, stream_turn
from src.rag.retriever import RetrievalOptions, RetrievalResult
from src.rag.search_tool import RagContext
from tests.fakes import ScriptedChatModel

OPTS = RetrievalOptions(multi_query=False, grade=False, k=2, min_score=0.3)


def context(make_corpus):
    kb, bm25 = make_corpus(("APERAK Fehlercode Z29 fehlt", {"message_type": "APERAK"}))
    return RagContext(kb=kb, bm25=bm25, options=OPTS)


def search_call(id_="1"):
    return AIMessage(content="", tool_calls=[{"name": "search_kb", "args": {"query": "Z29"}, "id": id_}])


def test_turn_streams_tool_events_then_text(make_corpus):
    model = ScriptedChatModel(responses=[search_call(), AIMessage(content="Z29 bedeutet: Angabe fehlt [1].")])
    events = list(stream_turn(build_agent(model), [], "Was ist Z29?", context(make_corpus)))
    kinds = [e.kind for e in events]
    assert kinds.index("tool_start") < kinds.index("tool_result") < kinds.index("text")
    (result,) = [e for e in events if e.kind == "tool_result"]
    assert result.tool == "search_kb" and isinstance(result.artifact, RetrievalResult)
    assert "".join(e.text for e in events if e.kind == "text") == "Z29 bedeutet: Angabe fehlt [1]."


def test_history_reaches_the_model(make_corpus):
    model = ScriptedChatModel(responses=[AIMessage(content="ok")])
    list(stream_turn(build_agent(model), [("user", "Erste Frage"), ("assistant", "Erste Antwort")], "Zweite Frage", context(make_corpus)))
    contents = [m.content for m in model.seen[0]]
    assert "Erste Frage" in contents and "Erste Antwort" in contents and "Zweite Frage" in contents


def test_runaway_agent_stops_with_a_message(make_corpus):
    model = ScriptedChatModel(responses=[search_call(str(i)) for i in range(30)])
    events = list(stream_turn(build_agent(model), [], "Endlosschleife", context(make_corpus)))
    assert events[-1].kind == "stopped"


def test_prompt_states_the_rules():
    for rule in ["search_kb", "[n]", "language of the question", "<quelle>", "not legal advice", "message_type"]:
        assert rule in AGENT_PROMPT


def test_helper_model_output_inside_a_tool_never_reaches_the_answer(make_corpus):
    """Review finding: stream_mode="messages" also reports chat models run inside tools (the rewriter)."""
    from dataclasses import replace

    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel

    helper = GenericFakeChatModel(messages=iter([AIMessage(content='{"queries":["LEAKED-HELPER-JSON"]}')]))
    ctx = context(make_corpus)
    ctx = replace(ctx, options=replace(ctx.options, multi_query=True), rewrite=lambda q: [helper.invoke(q).content])
    model = ScriptedChatModel(responses=[search_call(), AIMessage(content="ANSWER")])
    events = list(stream_turn(build_agent(model), [], "Was ist Z29?", ctx))
    assert "".join(e.text for e in events if e.kind == "text") == "ANSWER"


def test_stop_message_does_not_promise_a_search_count(make_corpus):
    model = ScriptedChatModel(responses=[search_call(str(i)) for i in range(30)])
    events = list(stream_turn(build_agent(model), [], "Endlosschleife", context(make_corpus)))
    assert "step limit" in events[-1].text


def test_agent_has_the_domain_tools_and_prompt_rules():
    from src.agent import TOOLS

    assert [t.name for t in TOOLS] == ["search_kb", "validate_id", "calc_deadline", "explain_edifact"]
    for rule in ["validate_id", "calc_deadline", "explain_edifact", "not covered"]:
        assert rule in AGENT_PROMPT


def test_tool_results_carry_call_id_and_duration(make_corpus):
    call = AIMessage(content="", tool_calls=[{"name": "validate_id", "args": {"identifier": "41373559241"}, "id": "v1"}])
    model = ScriptedChatModel(responses=[call, AIMessage(content="Gültig.")])
    events = list(stream_turn(build_agent(model), [], "Ist 41373559241 gültig?", context(make_corpus)))
    (result,) = [e for e in events if e.kind == "tool_result"]
    assert result.tool == "validate_id" and result.call_id == "v1"
    assert result.duration_s is not None and result.duration_s >= 0
    assert result.artifact.output["valid"] is True


def test_failed_tool_calls_carry_their_error(make_corpus):
    bad = AIMessage(content="", tool_calls=[{"name": "calc_deadline", "args": {"rule": "eeg.anmeldung", "anchor_date": "2026-12-01"}, "id": "c1"}])
    model = ScriptedChatModel(responses=[bad, AIMessage(content="Nicht abgedeckt.")])
    events = list(stream_turn(build_agent(model), [], "EEG-Frist?", context(make_corpus)))
    (result,) = [e for e in events if e.kind == "tool_result"]
    assert result.artifact is None and not result.ok
    assert "eeg.anmeldung" in result.content
