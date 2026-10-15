"""Split Markdown pages into heading-based sections, then into size-capped chunks."""

import re
from collections.abc import Callable
from dataclasses import dataclass, field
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
MAX_ROW_PREFIX_CHARS = 300
# Bump whenever chunking output changes; ingest re-indexes every file when it does.
# 1 = character cap, 2 = table-of-contents fix, 3 = e5 token cap, 4 = HTML markup removed (#46),
# 5 = one chunk per process-table row (#48), 6 = long deadline cells kept in full (#48),
# 7 = words hyphenated at a table-cell line break joined (#50).
CHUNKER_VERSION = "7"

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


# Process tables (GPKE, WiM, MaBiS) have the columns Nr. | Aktion | Frist | Hinweis/Bemerkung. pymupdf4llm breaks
# one process step into many lines with an empty Nr. cell and repeats the header at every page break, so a rule
# like "silence counts as confirmation" ended up in a chunk without its step, action and deadline.
_SEPARATOR = re.compile(r"^\s*\|(\s*:?-{3,}:?\s*\|)+\s*$")
_HEADER_LABEL = re.compile(r"^[\s*]*(nr\.|aktion|frist|hinweis\s*/\s*bemerkung)[\s*]*", re.IGNORECASE)


def _cells(line: str) -> list[str]:
    inner = line.strip().removeprefix("|").removesuffix("|")
    return [cell.strip() for cell in inner.split("|")]


def _process_columns(cells: list[str]) -> dict[int, str] | None:
    """Column index → role for a process-table header, or None for any other table."""
    filled = [(i, label) for i, cell in enumerate(cells) if (label := re.sub(r"[\s*_`]+", "", cell).lower())]
    if len(filled) < 3:
        return None
    (nr, a), (aktion, b), (frist, c) = filled[:3]
    if a == "nr." and b.startswith("aktion") and c.startswith("frist"):
        return {nr: "nr", aktion: "aktion", frist: "frist"}
    return None


@dataclass
class _Row:
    offset: int  # of its first line in the section text
    parts: dict[str, list[str]] = field(default_factory=lambda: {"nr": [], "aktion": [], "frist": [], "hinweis": []})

    def add(self, cells: list[str], columns: dict[int, str]) -> None:
        for i, cell in enumerate(cells):
            if cell:
                self.parts[columns.get(i, "hinweis")].append(cell)

    def text(self, role: str) -> str:
        return re.sub(r"\s+", " ", " ".join(self.parts[role])).strip()

    def prefix_and_body(self) -> tuple[str, str]:
        """The step line repeated on every piece, and the text to split. A deadline too long for the step
        line (GPKE Nr. 1: EEG rule first, the regular deadline after it) opens the body instead, never cut."""
        nr, aktion, frist, hinweis = (self.text(role) for role in ("nr", "aktion", "frist", "hinweis"))
        step = " · ".join(p for p in (f"Nr. {nr}" if nr else "", aktion) if p)
        if frist and len(full := f"{step} · Frist: {frist}") <= MAX_ROW_PREFIX_CHARS:
            return full, hinweis
        if len(step) > MAX_ROW_PREFIX_CHARS:
            step = step[: MAX_ROW_PREFIX_CHARS - 1] + "…"
        return step, "\n".join(p for p in (f"Frist: {frist}" if frist else "", hinweis) if p)


def _split_process_tables(text: str) -> list[tuple[int, str] | _Row]:
    """Split section text into prose runs (offset, text) and reassembled process-table rows."""
    lines = text.split("\n")
    offsets, offset = [], 0
    for line in lines:
        offsets.append(offset)
        offset += len(line) + 1
    items: list[tuple[int, str] | _Row] = []
    run: list[int] = []  # line indexes of the current prose run
    columns: dict[int, str] | None = None
    row: _Row | None = None

    def flush_run() -> None:
        if any(lines[i].strip() for i in run):
            items.append((offsets[run[0]], "\n".join(lines[i] for i in run)))
        run.clear()

    for i, line in enumerate(lines):
        is_table = line.lstrip().startswith("|")
        is_header = is_table and i + 1 < len(lines) and bool(_SEPARATOR.match(lines[i + 1]))
        header_columns = _process_columns(_cells(line)) if is_header else None
        if header_columns:
            if columns is None:
                flush_run()
            columns = header_columns
            # Page text sometimes leaks into a repeated header cell; keep what follows the label.
            if row is not None:
                row.add([_HEADER_LABEL.sub("", cell, count=1) for cell in _cells(line)], columns)
        elif columns is not None and (_SEPARATOR.match(line) or not line.strip()):
            continue
        elif columns is not None and is_table:  # a |---| line can also follow an ordinary row at a page break
            cells = _cells(line)
            nr = next(index for index, role in columns.items() if role == "nr")
            if row is None or (nr < len(cells) and cells[nr]):
                row = _Row(offsets[i])
                items.append(row)
            row.add(cells, columns)
        else:
            columns, row = None, None
            run.append(i)
    flush_run()
    return items


def _prefix(title: str, heading: str) -> str:
    prefix = f"{title} › {heading}" if heading else title
    return prefix if len(prefix) <= MAX_PREFIX_CHARS else prefix[: MAX_PREFIX_CHARS - 1] + "…"


def chunk_document(doc: SourceDoc, pages: list[Page], count_tokens: Callable[[str], int] | None = None) -> list[Document]:
    count = count_tokens or e5_token_counter()
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_TOKENS, chunk_overlap=CHUNK_OVERLAP_TOKENS, length_function=count
    )
    base = {k: v for k, v in doc.model_dump(mode="json", exclude={"licence"}).items() if v is not None}
    chunks: list[Document] = []

    def add(section: Section, prefix: str, body: str, offset: int) -> None:
        chunks.append(
            Document(
                page_content=f"{prefix}\n\n{body}",
                metadata={
                    **base,
                    "section": " › ".join(section.path),
                    "page": section.page_at(offset),
                    "chunk_id": f"{doc.file}:{len(chunks):05d}",
                },
            )
        )

    for section in split_sections(pages):
        prefix = _prefix(doc.title, " › ".join(section.path))
        for item in _split_process_tables(section.text):
            if isinstance(item, _Row):
                # Every piece of a long row repeats its step, action and deadline.
                row_prefix, body = item.prefix_and_body()
                row_splitter = RecursiveCharacterTextSplitter(
                    chunk_size=CHUNK_TOKENS - count(row_prefix), chunk_overlap=CHUNK_OVERLAP_TOKENS, length_function=count
                )
                for piece in row_splitter.split_text(body) if body else [""]:
                    add(section, prefix, f"{row_prefix}\n{piece}".strip(), item.offset)
                continue
            run_offset, run_text = item
            # Locate each piece ourselves: the splitter's add_start_index mixes token and character units and
            # returns -1 or an earlier duplicate on repeated text (common in AHB tables). A piece starts inside
            # the previous one (overlap) or just after it, so search only that window.
            prev_start, prev_end = -1, 0
            for piece in splitter.split_text(run_text):
                found = run_text.rfind(piece, prev_start + 1, prev_end + len(piece) + 2)
                start = found if found >= 0 else prev_end
                prev_start, prev_end = start, start + len(piece)
                add(section, prefix, piece, run_offset + start)
    return chunks
