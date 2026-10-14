"""PDF → Markdown per page, and removal of repeated page headers and footers."""

import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Page:
    number: int  # 1-based
    markdown: str


def pdf_to_pages(path: Path) -> list[Page]:
    import pymupdf4llm  # heavy import, deferred

    chunks = pymupdf4llm.to_markdown(str(path), page_chunks=True)
    return [Page(number, clean_markup(chunk["text"])) for number, chunk in enumerate(chunks, start=1)]


_LINE_BREAK = re.compile(r"<br\s*/?>", re.IGNORECASE)
_INLINE_TAG = re.compile(r"</?(mark|sup|sub|u|b|i|em|strong|span)\b[^>]*>", re.IGNORECASE)


def clean_markup(text: str) -> str:
    """Remove the HTML pymupdf4llm leaves in table cells and highlights: <br> becomes a space, inline tags go."""
    return _INLINE_TAG.sub("", _LINE_BREAK.sub(" ", text))


def _normalise(line: str) -> str:
    return re.sub(r"\d+", "#", line.strip())


def _protected(line: str) -> bool:
    """Table rows and headings repeat legitimately on many pages."""
    stripped = line.lstrip()
    return stripped.startswith("|") or stripped.startswith("#")


def strip_repeated_lines(pages: list[Page], min_share: float = 0.6) -> list[Page]:
    """Drop lines (ignoring digits) that appear on at least min_share of the pages."""
    if len(pages) < 3:
        return list(pages)
    counts: Counter[str] = Counter()
    for page in pages:
        counts.update({_normalise(l) for l in page.markdown.splitlines() if l.strip() and not _protected(l)})
    repeated = {line for line, n in counts.items() if n / len(pages) >= min_share}

    def keep(line: str) -> bool:
        return _protected(line) or not line.strip() or _normalise(line) not in repeated

    return [Page(p.number, "\n".join(l for l in p.markdown.splitlines() if keep(l)).strip()) for p in pages]
