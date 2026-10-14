from langchain.agents import create_agent
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from src.rag.retriever import RetrievalOptions, RetrievalResult
from src.rag.search_tool import RagContext, citation_offset, search_kb
from tests.fakes import ScriptedChatModel

OPTS = RetrievalOptions(multi_query=False, grade=False, hybrid=True, k=2, min_score=0.3)


def call(id_, **args):
    return AIMessage(content="", tool_calls=[{"name": "search_kb", "args": args, "id": id_}])


def run_agent(make_corpus, *responses):
    kb, bm25 = make_corpus(
        ("APERAK Fehlercode Z29 fehlt", {"message_type": "APERAK"}),
        ("APERAK Fehlercode Z35 Format", {"message_type": "APERAK"}),
        ("UTILMD Anmeldung Frist", {"message_type": "UTILMD"}),
    )
    agent = create_agent(model=ScriptedChatModel(responses=list(responses)), tools=[search_kb], context_schema=RagContext)
    out = agent.invoke({"messages": [HumanMessage("Frage")]}, context=RagContext(kb=kb, bm25=bm25, options=OPTS))
    return [m for m in out["messages"] if isinstance(m, ToolMessage)]


def test_model_sees_only_the_search_arguments():
    assert set(search_kb.tool_call_schema.model_json_schema()["properties"]) == {"query", "message_type", "doc_type", "format_version"}


def test_agent_filled_filter_reaches_the_search(make_corpus):
    (tool,) = run_agent(make_corpus, call("1", query="Fehlercode Z29", message_type="APERAK"), AIMessage(content="fertig"))
    assert isinstance(tool.artifact, RetrievalResult)
    assert tool.artifact.steps.filters == {"message_type": "APERAK"}
    assert all(c.metadata["message_type"] == "APERAK" for c in tool.artifact.chunks)
    assert '<quelle id="1"' in tool.content


def test_second_search_in_a_turn_continues_the_numbering(make_corpus):
    first, second = run_agent(
        make_corpus,
        call("1", query="Fehlercode Z29", message_type="APERAK"),
        call("2", query="Anmeldung Frist", message_type="UTILMD"),
        AIMessage(content="fertig"),
    )
    n = len(first.artifact.chunks)
    assert f'<quelle id="{n + 1}"' in second.content
    assert '<quelle id="1"' not in second.content


def test_citation_offset_resets_at_each_question():
    class Fake:
        def __init__(self, count):
            self.chunks = [None] * count

    old = ToolMessage(content="", tool_call_id="a", name="search_kb", artifact=Fake(4))
    new = ToolMessage(content="", tool_call_id="b", name="search_kb", artifact=Fake(3))
    assert citation_offset([HumanMessage("q1"), old, HumanMessage("q2"), new]) == 3


def test_parallel_searches_get_separate_citation_blocks(make_corpus):
    """Review finding: two search_kb calls in one AIMessage both started at [1]."""
    parallel = AIMessage(
        content="",
        tool_calls=[
            {"name": "search_kb", "args": {"query": "Fehlercode Z29", "message_type": "APERAK"}, "id": "a"},
            {"name": "search_kb", "args": {"query": "Anmeldung Frist", "message_type": "UTILMD"}, "id": "b"},
        ],
    )
    first, second = sorted(run_agent(make_corpus, parallel, AIMessage(content="fertig")), key=lambda m: m.tool_call_id)
    assert first.artifact.first_citation == 1
    assert second.artifact.first_citation == 1 + OPTS.k
    assert f'<quelle id="{1 + OPTS.k}"' in second.content


def test_sequential_searches_number_contiguously(make_corpus):
    first, second = run_agent(
        make_corpus,
        call("1", query="Fehlercode Z29", message_type="APERAK"),
        call("2", query="Anmeldung Frist", message_type="UTILMD"),
        AIMessage(content="fertig"),
    )
    assert second.artifact.first_citation == 1 + len(first.artifact.chunks)


def test_a_search_after_parallel_searches_continues_after_the_highest_number():
    """Final review I1: summing counts reused [11] and [12] after a graded-down parallel block."""

    class Art:
        def __init__(self, first, count):
            self.first_citation, self.chunks = first, [None] * count

    a = ToolMessage(content="", tool_call_id="a", name="search_kb", artifact=Art(1, 4))  # 2 passages dropped by grading
    b = ToolMessage(content="", tool_call_id="b", name="search_kb", artifact=Art(7, 6))  # reserved block 7-12
    assert citation_offset([HumanMessage("q"), a, b]) == 12
