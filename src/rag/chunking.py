"""Split Markdown pages into heading-based sections, then into size-capped chunks."""

import re
from dataclasses import dataclass

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src.rag.pdf import Page
from src.rag.sources import SourceDoc

# multilingual-e5-base reads at most 512 tokens: 1,400 characters (~400 tokens) plus the heading prefix fit.
CHUNK_SIZE = 1400
CHUNK_OVERLAP = 200

_HEADING = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
# pymupdf4llm marks the table of contents as a top-level heading; keeping it would prefix every later section.
_TOC_TITLES = {"inhaltsverzeichnis", "inhalt", "table of contents", "contents"}
_SPLITTER = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP, add_start_index=True)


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


def chunk_document(doc: SourceDoc, pages: list[Page]) -> list[Document]:
    base = {k: v for k, v in doc.model_dump(mode="json", exclude={"licence"}).items() if v is not None}
    chunks: list[Document] = []
    for section in split_sections(pages):
        heading = " › ".join(section.path)
        prefix = f"{doc.title} › {heading}" if heading else doc.title
        for piece in _SPLITTER.create_documents([section.text]):
            chunks.append(
                Document(
                    page_content=f"{prefix}\n\n{piece.page_content}",
                    metadata={
                        **base,
                        "section": heading,
                        "page": section.page_at(piece.metadata["start_index"]),
                        "chunk_id": f"{doc.file}:{len(chunks):05d}",
                    },
                )
            )
    return chunks
