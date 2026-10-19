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


def test_broad_question_answers_after_the_search_cap_instead_of_stopping(make_corpus):
    """Live 2026-10-19: "Welche Prüfidentifikatoren gibt es für UTILMD" searched six times and hit the step limit."""
    from src.agent import MAX_SEARCHES

    model = ScriptedChatModel(responses=[*(search_call(str(i)) for i in range(MAX_SEARCHES + 2)), AIMessage(content="Antwort [1].")])
    events = list(stream_turn(build_agent(model), [], "Welche Prüfidentifikatoren gibt es für UTILMD?", context(make_corpus)))
    assert "stopped" not in [e.kind for e in events]
    assert "".join(e.text for e in events if e.kind == "text") == "Antwort [1]."
    ran = [e for e in events if e.kind == "tool_result" and e.ok]
    assert len(ran) == MAX_SEARCHES
    blocked = [e for e in events if e.kind == "tool_result" and not e.ok]
    assert blocked and all("limit" in e.content for e in blocked)


def test_search_cap_is_a_build_option(make_corpus):
    model = ScriptedChatModel(responses=[*(search_call(str(i)) for i in range(4)), AIMessage(content="Antwort.")])
    events = list(stream_turn(build_agent(model, max_searches=2), [], "Breite Frage?", context(make_corpus)))
    assert len([e for e in events if e.kind == "tool_result" and e.ok]) == 2
    assert events[-1].kind == "text"


def test_the_slider_maximum_still_leaves_steps_to_answer(make_corpus):
    """MAX_STEPS must cover the sidebar's highest search limit (8) plus the blocked call and the answer."""
    model = ScriptedChatModel(responses=[*(search_call(str(i)) for i in range(10)), AIMessage(content="Antwort.")])
    events = list(stream_turn(build_agent(model, max_searches=8), [], "Breite Frage?", context(make_corpus)))
    assert len([e for e in events if e.kind == "tool_result" and e.ok]) == 8
    assert events[-1].kind == "text"


def test_prompt_says_what_to_do_at_the_search_cap():
    assert "search limit" in AGENT_PROMPT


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


def test_turn_usage_collects_answer_helper_and_jev_grading(make_corpus):
    """The callback must see the helper model run inside search_kb, and Jev usage must survive the tool thread."""
    from dataclasses import replace

    from src import observability as obs
    from src.rag.grading import make_grader
    from tests.fakes import FakeClassifier

    def used(i, o, model):
        return {"usage_metadata": {"input_tokens": i, "output_tokens": o, "total_tokens": i + o},
                "response_metadata": {"model_name": model}}

    # Non-streaming fake: GenericFakeChatModel drops usage_metadata when the graph makes nested models stream.
    helper = ScriptedChatModel(responses=[AIMessage(content="APERAK Z29", **used(30, 5, "openai/helper"))], seen=[])
    ctx = context(make_corpus)
    ctx = replace(ctx, options=replace(ctx.options, multi_query=True, grade=True, min_grade=0.0),
                  rewrite=lambda q: [helper.invoke(q).content], grade=make_grader(FakeClassifier({"p0": 2.5})))
    model = ScriptedChatModel(responses=[
        AIMessage(content="", tool_calls=[{"name": "search_kb", "args": {"query": "APERAK Fehlercode"}, "id": "1"}],
                  **used(100, 10, "openai/gpt-6-luna")),
        AIMessage(content="Antwort [1].", **used(200, 20, "openai/gpt-6-luna")),
    ], seen=[])

    usage = obs.TurnUsage()
    with obs.recording(usage):
        list(stream_turn(build_agent(model), [], "Was ist Z29?", ctx, callbacks=[obs.UsageCallback(usage)]))

    assert usage.by_model["openai/gpt-6-luna"] == [300, 30]
    assert usage.by_model["openai/helper"] == [30, 5]
    assert usage.by_model["typesafe/jev-1.13"] == [50, 1]


def test_tool_duration_excludes_the_models_argument_streaming(make_corpus):
    """Phase 4 review finding: measured from the first streamed tool-call chunk, the card included the model's typing."""
    import time

    from langchain.tools import tool
    from langchain_core.messages import AIMessageChunk
    from langchain_core.outputs import ChatGenerationChunk

    @tool
    def fast(x: str) -> str:
        """Returns at once."""
        return "done"

    class SlowStreamingModel(ScriptedChatModel):
        def _stream(self, messages, stop=None, run_manager=None, **kwargs):
            if self.responses[0].tool_calls:
                self.responses.pop(0)
                yield ChatGenerationChunk(message=AIMessageChunk(content="", tool_call_chunks=[
                    {"name": "fast", "args": "", "id": "f", "index": 0}]))
                time.sleep(0.3)  # the model is still streaming the arguments
                yield ChatGenerationChunk(message=AIMessageChunk(content="", tool_call_chunks=[
                    {"name": None, "args": '{"x": "a"}', "id": None, "index": 0}]))
            else:
                yield ChatGenerationChunk(message=AIMessageChunk(content=self.responses.pop(0).content))

    model = SlowStreamingModel(responses=[
        AIMessage(content="", tool_calls=[{"name": "fast", "args": {"x": "a"}, "id": "f"}]), AIMessage(content="fertig"),
    ], seen=[])
    events = list(stream_turn(build_agent(model, tools=[fast]), [], "?", context(make_corpus)))
    (result,) = [e for e in events if e.kind == "tool_result"]
    assert result.duration_s < 0.1


def test_prompt_has_the_answer_discipline_rules_from_the_ragas_run():
    """#47: RAGAs found added qualifiers, a contradicted source after a retrieval miss, and an English question answered
    in German (docs/evaluation.md)."""
    prompt = AGENT_PROMPT.lower()
    assert "unverzüglich" in prompt  # no qualifiers the passage does not give for that step
    assert "never state the opposite" in prompt
    assert "even when the passages are german" in prompt


class FakeAgent:
    """Stands in for a compiled agent: streams one answer, or raises before or after a tool call."""

    def __init__(self, error=None, after_tool=False, text="Antwort"):
        self.error, self.after_tool, self.text = error, after_tool, text

    def stream(self, inputs, context=None, stream_mode=None, config=None):
        if self.after_tool:
            yield AIMessage(content="", tool_calls=[{"name": "search_kb", "args": {"query": "q"}, "id": "c1"}]), {"langgraph_node": "model"}
        if self.error:
            raise self.error
        yield AIMessage(content=self.text), {"langgraph_node": "model"}


def _status(cls, code):
    import httpx

    request = httpx.Request("POST", "https://openrouter.ai/api/v1/chat/completions")
    return cls(message="boom", response=httpx.Response(code, request=request), body=None)


def _run(agents, models):
    from src.agent import stream_with_fallback

    built = []

    def build(model):
        built.append(model)
        return agents[model]

    return built, stream_with_fallback(build, models, [], "Frage?", context=None)


def test_unavailable_model_falls_back_and_says_so():
    import openai

    agents = {"a/one": FakeAgent(error=_status(openai.NotFoundError, 404)), "b/two": FakeAgent(text="Antwort von b")}
    built, events = _run(agents, ["a/one", "b/two"])
    events = list(events)
    assert built == ["a/one", "b/two"]
    assert events[0].kind == "fallback" and events[0].tool == "b/two"
    assert "a/one" in events[0].text and "b/two" in events[0].text
    assert [e.text for e in events if e.kind == "text"] == ["Antwort von b"]


def test_no_fallback_after_a_tool_already_ran():
    import openai
    import pytest

    agents = {"a/one": FakeAgent(error=_status(openai.NotFoundError, 404), after_tool=True), "b/two": FakeAgent()}
    built, events = _run(agents, ["a/one", "b/two"])
    with pytest.raises(openai.NotFoundError):
        list(events)
    assert built == ["a/one"]


def test_no_fallback_for_a_rate_limit():
    import openai
    import pytest

    agents = {"a/one": FakeAgent(error=_status(openai.RateLimitError, 429)), "b/two": FakeAgent()}
    built, events = _run(agents, ["a/one", "b/two"])
    with pytest.raises(openai.RateLimitError):
        list(events)
    assert built == ["a/one"]


def test_when_the_fallback_is_unavailable_too_its_error_surfaces():
    import openai
    import pytest

    agents = {"a/one": FakeAgent(error=_status(openai.NotFoundError, 404)),
              "b/two": FakeAgent(error=_status(openai.PermissionDeniedError, 403))}
    built, events = _run(agents, ["a/one", "b/two"])
    with pytest.raises(openai.PermissionDeniedError):
        list(events)
    assert built == ["a/one", "b/two"]
