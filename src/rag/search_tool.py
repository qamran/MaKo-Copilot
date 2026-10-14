"""search_kb: the agent's tool for the knowledge base. The agent fills the filters (D4); the sidebar sets the options."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from typing import Any, Literal

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from pydantic import BaseModel, Field

from src.rag.answer import format_context
from src.rag.bm25 import BM25Index
from src.rag.retriever import Filters, RetrievalOptions, RetrievalResult, search


@dataclass
class RagContext:
    kb: Any
    bm25: BM25Index
    options: RetrievalOptions
    rewrite: Callable[[str], list[str]] | None = None
    grade: Callable | None = None
    user_message: str = ""  # the latest question, so tools can read pasted content exactly


class SearchKbArgs(BaseModel):
    query: str = Field(description="What to look up, in German or English. Keep codes such as Z29 or 55001 exactly.")
    message_type: Literal["UTILMD", "MSCONS", "APERAK"] | None = Field(
        None, description="Set only when the question is about this EDIFACT message type."
    )
    doc_type: Literal["law", "festlegung", "mig", "ahb", "overview"] | None = Field(
        None,
        description="law = MsbG; festlegung = BNetzA process rules (GPKE, WiM, MaBiS, deadlines); "
        "mig = message structure; ahb = rules per use case and APERAK error codes; overview = list of Prüfidentifikatoren.",
    )
    format_version: str | None = Field(None, description="Validity date of a format release, e.g. 2026-10-01. Usually leave empty.")


def citation_offset(messages) -> int:
    """The highest citation number search_kb handed out since the latest user question.

    Not a count: parallel calls reserve blocks of k numbers, and grading can return fewer passages than reserved."""
    highest = 0
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            break
        if isinstance(message, ToolMessage) and message.name == "search_kb" and message.artifact is not None:
            first = getattr(message.artifact, "first_citation", 1)
            highest = max(highest, first + len(message.artifact.chunks) - 1)
    return highest


def parallel_slot(messages, tool_call_id: str | None) -> int:
    """Position of this call among the search_kb calls of the latest AI message.

    Parallel calls run on the same state and cannot see each other's results, so each one
    reserves a block of k citation numbers instead of counting results.
    """
    for message in reversed(messages):
        if isinstance(message, AIMessage) and message.tool_calls:
            ids = [c.get("id") for c in message.tool_calls if c.get("name") == "search_kb"]
            return ids.index(tool_call_id) if tool_call_id in ids else 0
    return 0


@tool(args_schema=SearchKbArgs, response_format="content_and_artifact")
def search_kb(
    query: str,
    runtime: ToolRuntime[RagContext],
    message_type: str | None = None,
    doc_type: str | None = None,
    format_version: str | None = None,
) -> tuple[str, RetrievalResult]:
    """Search the MaKo knowledge base: BNetzA determinations (GPKE, WiM, MaBiS), EDI@Energy guides (UTILMD, MSCONS, APERAK, Prüfidentifikatoren) and the MsbG. Returns numbered passages to cite as [n]."""
    ctx = runtime.context
    filters = Filters(message_type=message_type, doc_type=doc_type, format_version=format_version)
    result = search(query, ctx.kb, ctx.bm25, filters, ctx.options, rewrite=ctx.rewrite, grade=ctx.grade)
    messages = runtime.state["messages"]
    start = citation_offset(messages) + parallel_slot(messages, runtime.tool_call_id) * ctx.options.k + 1
    return format_context(result.chunks, start=start), replace(result, first_citation=start)
