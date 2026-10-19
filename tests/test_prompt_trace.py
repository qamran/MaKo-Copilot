from dataclasses import replace

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, SystemMessage

from src.agent import build_agent, stream_turn
from src.observability import PromptTrace
from src.rag.retriever import RetrievalOptions
from src.rag.search_tool import RagContext
from tests.fakes import ScriptedChatModel

OPTS = RetrievalOptions(multi_query=False, grade=False, k=2, min_score=0.3)


def context(make_corpus):
    kb, bm25 = make_corpus(("APERAK Fehlercode Z29 fehlt", {"message_type": "APERAK"}))
    return RagContext(kb=kb, bm25=bm25, options=OPTS)


def search_then_answer():
    return ScriptedChatModel(responses=[
        AIMessage(content="", tool_calls=[{"name": "search_kb", "args": {"query": "APERAK Z29"}, "id": "1"}]),
        AIMessage(content="Z29 bedeutet: Angabe fehlt [1]."),
    ])


def run(agent_model, ctx, history=(), question="Was ist Z29?"):
    trace = PromptTrace()
    list(stream_turn(build_agent(agent_model), list(history), question, ctx, callbacks=[trace]))
    return trace


def test_each_answer_model_call_records_what_was_sent_and_returned(make_corpus):
    trace = run(search_then_answer(), context(make_corpus), history=[("user", "Vorher"), ("assistant", "Antwort")])
    first, second = trace.calls
    assert [c.role for c in trace.calls] == ["answer", "answer"]
    assert first.sent[0]["role"] == "system" and "MaKo Copilot" in first.sent[0]["content"]
    assert [m["role"] for m in first.sent] == ["system", "user", "assistant", "user"]
    assert first.sent[-1]["content"] == "Was ist Z29?"
    assert first.reply["tool_calls"] == [{"name": "search_kb", "args": {"query": "APERAK Z29"}}]
    tool_message = second.sent[-1]
    assert tool_message["role"] == "tool" and tool_message["name"] == "search_kb" and "<quelle" in tool_message["content"]
    assert second.sent[-2]["tool_calls"] == [{"name": "search_kb", "args": {"query": "APERAK Z29"}}]
    assert second.reply == {"content": "Z29 bedeutet: Angabe fehlt [1].", "tool_calls": []}
    assert second.seconds is not None and second.seconds >= 0


def test_helper_calls_inside_a_tool_are_labelled_helper(make_corpus):
    helper = GenericFakeChatModel(messages=iter([AIMessage(content="Z29 Bedeutung APERAK")]))
    ctx = context(make_corpus)
    ctx = replace(ctx, options=replace(ctx.options, multi_query=True),
                  rewrite=lambda q: [helper.invoke([SystemMessage("Schreibe Suchanfragen."), ("user", q)]).content])
    trace = run(search_then_answer(), ctx)
    assert [c.role for c in trace.calls] == ["answer", "helper", "answer"]
    helper_call = trace.calls[1]
    assert helper_call.sent[0] == {"role": "system", "content": "Schreibe Suchanfragen.", "tool_calls": [], "name": ""}
    assert helper_call.reply["content"] == "Z29 Bedeutung APERAK"


def test_a_failed_call_is_kept_with_its_error(make_corpus):
    class Broken(ScriptedChatModel):
        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            raise RuntimeError("provider down")

    trace = PromptTrace()
    try:
        list(stream_turn(build_agent(Broken(responses=[])), [], "Frage?", context(make_corpus), callbacks=[trace]))
    except RuntimeError:
        pass
    (call,) = trace.calls
    assert call.reply is None and "provider down" in call.error
    assert call.sent[-1]["content"] == "Frage?"
