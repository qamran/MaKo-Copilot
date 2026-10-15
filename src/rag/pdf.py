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


# A word broken across a table-cell line arrives as 'Verpflichtungs-<br>anfrage' (#50). German coordination
# ('Ein-<br>und Ausspeisung') keeps its hyphen and gets a space like any other <br>.
_COORDINATION = re.compile(r"-\s*<br\s*/?>\s*(?=(und|oder|bzw|sowie|bis|als|noch|wie)\b)", re.IGNORECASE)
_SPLIT_WORD = re.compile(r"(?<=[a-zäöüß])-\s*<br\s*/?>\s*(?=[a-zäöüß])")
_SPLIT_COMPOUND = re.compile(r"(?<=\w)-\s*<br\s*/?>\s*(?=\w)")


def clean_markup(text: str) -> str:
    """Remove the HTML pymupdf4llm leaves in table cells and highlights: words hyphenated at a <br> are joined
    (a compound like 'UTILMD-Nachrichtenbeschreibung' keeps its hyphen), any other <br> becomes a space, inline tags go."""
    text = _COORDINATION.sub("- ", text)
    text = _SPLIT_WORD.sub("", text)
    text = _SPLIT_COMPOUND.sub("-", text)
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
