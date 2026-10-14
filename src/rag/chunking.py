"""Split Markdown pages into heading-based sections, then into size-capped chunks."""

import re
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.rag.pdf import Page
from src.rag.sources import SourceDoc

# multilingual-e5-base reads at most 512 tokens and silently drops the rest. Chunks are measured with its own
# tokenizer: Markdown tables from the AHB/MIG tokenize far denser than prose, so a character cap is not enough.
E5_MODEL = "intfloat/multilingual-e5-base"
E5_MAX_TOKENS = 512
CHUNK_TOKENS = 400  # body; the "passage: " marker and the heading prefix use the rest
CHUNK_OVERLAP_TOKENS = 60
MAX_PREFIX_CHARS = 200
# Bump whenever chunking output changes; ingest re-indexes every file when it does.
# 1 = character cap, 2 = table-of-contents fix, 3 = e5 token cap, 4 = HTML markup removed (#46).
CHUNKER_VERSION = "4"

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
# pymupdf4llm marks the table of contents as a top-level heading; keeping it would prefix every later section.
_TOC_TITLES = {"inhaltsverzeichnis", "inhalt", "table of contents", "contents"}


@lru_cache(maxsize=1)
def e5_token_counter() -> Callable[[str], int]:
    from transformers import AutoTokenizer  # heavy import, deferred

    tokenizer = AutoTokenizer.from_pretrained(E5_MODEL)
    return lambda text: len(tokenizer(text, add_special_tokens=True)["input_ids"])


@dataclass(frozen=True)
class Section:
    path: tuple[str, ...]
    text: str
    page_starts: tuple[tuple[int, int], ...]  # (character offset in text, page number), ascending

    def page_at(self, offset: int) -> int:
        page = self.page_starts[0][1]
        for start, number in self.page_starts:
            if start > offset:
                break
            page = number
        return page


def _clean_heading(text: str) -> str:
    return re.sub(r"[*_`]+", "", text).strip()


def split_sections(pages: list[Page]) -> list[Section]:
    sections: list[Section] = []
    stack: list[tuple[int, str]] = []
    lines: list[tuple[int, str]] = []  # (page number, line) of the current section

    def flush() -> None:
        if not any(line.strip() for _, line in lines):
            return
        parts, page_starts, offset, last_page = [], [], 0, None
        for page, line in lines:
            if page != last_page:
                page_starts.append((offset, page))
                last_page = page
            parts.append(line)
            offset += len(line) + 1
        sections.append(Section(tuple(title for _, title in stack), "\n".join(parts), tuple(page_starts)))

    for page in pages:
        for line in page.markdown.splitlines():
            match = _HEADING.match(line)
            if match:
                flush()
                lines.clear()
                level, title = len(match.group(1)), _clean_heading(match.group(2))
                while stack and stack[-1][0] >= level:
                    stack.pop()
                if title and title.lower() not in _TOC_TITLES:
                    stack.append((level, title))
            else:
                lines.append((page.number, line))
    flush()
    return sections


def _prefix(title: str, heading: str) -> str:
    prefix = f"{title} › {heading}" if heading else title
    return prefix if len(prefix) <= MAX_PREFIX_CHARS else prefix[: MAX_PREFIX_CHARS - 1] + "…"


def chunk_document(doc: SourceDoc, pages: list[Page], count_tokens: Callable[[str], int] | None = None) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_TOKENS,
        chunk_overlap=CHUNK_OVERLAP_TOKENS,
        length_function=count_tokens or e5_token_counter(),
    )
    base = {k: v for k, v in doc.model_dump(mode="json", exclude={"licence"}).items() if v is not None}
    chunks: list[Document] = []
    for section in split_sections(pages):
        heading = " › ".join(section.path)
        prefix = _prefix(doc.title, heading)
        # Locate each piece ourselves: the splitter's add_start_index mixes token and character units and
        # returns -1 or an earlier duplicate on repeated text (common in AHB tables). A piece starts inside
        # the previous one (overlap) or just after it, so search only that window.
        prev_start, prev_end = -1, 0
        for piece in splitter.split_text(section.text):
            found = section.text.rfind(piece, prev_start + 1, prev_end + len(piece) + 2)
            start = found if found >= 0 else prev_end
            prev_start, prev_end = start, start + len(piece)
            chunks.append(
                Document(
                    page_content=f"{prefix}\n\n{piece}",
                    metadata={
                        **base,
                        "section": heading,
                        "page": section.page_at(start),
                        "chunk_id": f"{doc.file}:{len(chunks):05d}",
                    },
                )
            )
    return chunks
