"""Formatting retrieved passages for the model (<quelle> blocks) and reading text out of model streams."""

import re
from collections.abc import Iterable, Iterator

from langchain_core.messages import BaseMessageChunk

from src.rag.retriever import ScoredChunk

_TAG = re.compile(r"<\s*/?\s*quelle", re.IGNORECASE)


def _attr(value) -> str:
    """Attribute values come from PDF headings, so they are untrusted like the body."""
    return " ".join(_TAG.sub("[quelle", str(value)).replace('"', "'").split())


def format_context(chunks: list[ScoredChunk], start: int = 1) -> str:
    if not chunks:
        return "(No passages were found in the knowledge base.)"
    blocks = []
    for n, c in enumerate(chunks, start=start):
        m = c.metadata
        body = _TAG.sub("[quelle", c.text)
        blocks.append(
            f'<quelle id="{n}" title="{_attr(m.get("title", ""))}" section="{_attr(m.get("section", ""))}" '
            f'page="{_attr(m.get("page", ""))}">\n{body}\n</quelle>'
        )
    return "\n\n".join(blocks)


def iter_text(stream: Iterable[BaseMessageChunk]) -> Iterator[str]:
    """Yield only the visible text of a chat-model stream."""
    for chunk in stream:
        content = chunk.content
        if isinstance(content, str):
            if content:
                yield content
            continue
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text" and block.get("text"):
                yield block["text"]
