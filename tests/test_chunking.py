from src.rag.chunking import CHUNK_TOKENS, chunk_document, split_sections
from src.rag.pdf import Page
from src.rag.sources import SourceDoc

DOC = SourceDoc(
    file="gpke-teil2.pdf",
    title="GPKE Teil 2",
    doc_type="festlegung",
    source_url="https://example.org/gpke2.pdf",
    licence="test",
)


def test_sections_follow_the_heading_hierarchy():
    pages = [
        Page(1, "Vorwort ohne Überschrift\n# 1 Lieferbeginn\nText A\n## 1.1 Fristen\nText B"),
        Page(2, "Text C\n# 2 Lieferende\nText D"),
    ]
    sections = split_sections(pages)
    assert [s.path for s in sections] == [
        (),
        ("1 Lieferbeginn",),
        ("1 Lieferbeginn", "1.1 Fristen"),
        ("2 Lieferende",),
    ]
    assert sections[2].text.split() == ["Text", "B", "Text", "C"]


def test_section_spanning_pages_knows_its_page_per_offset():
    pages = [Page(3, "# Fristen\nzeile auf seite drei"), Page(4, "zeile auf seite vier")]
    (section,) = split_sections(pages)
    assert section.page_at(0) == 3
    assert section.page_at(section.text.index("vier")) == 4


def test_heading_markup_is_cleaned():
    (section,) = split_sections([Page(1, "## **1.2 Anmeldung**\nText")])
    assert section.path == ("1.2 Anmeldung",)


def test_empty_sections_are_dropped():
    sections = split_sections([Page(1, "# A\n\n# B\nInhalt")])
    assert [s.path for s in sections] == [("B",)]


def test_chunks_carry_prefix_and_metadata():
    chunks = chunk_document(DOC, [Page(7, "# 1 Lieferbeginn\n## 1.1 Fristen\nDie Anmeldung muss rechtzeitig eingehen.")])
    assert len(chunks) == 1
    c = chunks[0]
    assert c.page_content.startswith("GPKE Teil 2 › 1 Lieferbeginn › 1.1 Fristen\n\n")
    assert "Die Anmeldung muss rechtzeitig eingehen." in c.page_content
    assert c.metadata["section"] == "1 Lieferbeginn › 1.1 Fristen"
    assert c.metadata["page"] == 7
    assert c.metadata["chunk_id"] == "gpke-teil2.pdf:00000"
    assert c.metadata["doc_type"] == "festlegung"
    assert c.metadata["source_url"] == "https://example.org/gpke2.pdf"
    assert "licence" not in c.metadata
    assert None not in c.metadata.values()
    assert "message_type" not in c.metadata


def words(text: str) -> int:
    return len(text.split())


def test_long_sections_are_split_within_the_token_cap():
    sentence = "Der Netzbetreiber prüft die Anmeldung und antwortet fristgerecht. "
    pages = [Page(1, "# Lange Sektion\n" + sentence * 160), Page(2, sentence * 160)]
    chunks = chunk_document(DOC, pages, count_tokens=words)
    prefix = "GPKE Teil 2 › Lange Sektion\n\n"
    assert len(chunks) > 3
    assert all(words(c.page_content[len(prefix):]) <= CHUNK_TOKENS for c in chunks)
    assert chunks[0].metadata["page"] == 1
    assert chunks[-1].metadata["page"] == 2
    assert [c.metadata["chunk_id"] for c in chunks] == [f"gpke-teil2.pdf:{n:05d}" for n in range(len(chunks))]


def test_table_chunks_fit_the_e5_input_limit():
    """Markdown tables tokenize far denser than prose; every chunk must fit e5's 512 tokens."""
    from src.rag.chunking import E5_MAX_TOKENS, e5_token_counter

    row = "|SG10<br>**CCI**||00081||Muss [36]|||[36] Wenn SG10 CAV Z66 vorhanden|\n"
    long_title = "UTILMD AHB Strom 2.2 (konsolidierte Lesefassung, Stand 29.06.2026)"
    doc = DOC.model_copy(update={"title": long_title})
    chunks = chunk_document(doc, [Page(1, "# 8.5 Anmeldung zu einer neuen erzeugenden Marktlokation\n" + row * 300)])
    count = e5_token_counter()
    assert len(chunks) > 1
    assert max(count("passage: " + c.page_content) for c in chunks) <= E5_MAX_TOKENS


def test_overlong_heading_prefix_is_shortened():
    from src.rag.chunking import MAX_PREFIX_CHARS

    title = "Sehr langer Titel " * 20
    (c,) = chunk_document(DOC.model_copy(update={"title": title}), [Page(1, "# Abschnitt\nText")], count_tokens=words)
    assert len(c.page_content.split("\n\n", 1)[0]) <= MAX_PREFIX_CHARS


def test_table_of_contents_heading_is_not_part_of_the_path():
    pages = [Page(1, "# Inhaltsverzeichnis\n1 Einleitung ..... 3\n## 2.1 Ortsangabe des AHB-Fehlers\nText")]
    assert [s.path for s in split_sections(pages)] == [(), ("2.1 Ortsangabe des AHB-Fehlers",)]


# A GPKE process table as pymupdf4llm extracts it: row Nr. 4 continues over a page break, the header is repeated
# in the middle of the row, and continuation lines (empty first cell) carry text in their own columns.
PROCESS_TABLE_PAGES = [
    Page(
        20,
        "## 2.1.2 SD: Lieferbeginn\n"
        "Einleitender Satz vor der Tabelle.\n\n"
        "|**Nr.**|**Aktion**|**Frist**|**Hinweis/Bemerkung**|\n"
        "|---|---|---|---|\n"
        "|3|Anfrage zur Beendigung der Zuordnung|Parallel zu Nr. 2.|Der NB teilt dem LFA mit, dass eine Anmeldung vorliegt.|\n"
        "||||Hinweis: Die Anfrage ist auch dann zu versenden.|\n"
        "|4|Antwort auf Anfrage zur Beendigung der|Unverzüglich, jedoch spätester ÜZ ist|Die Anfrage dient der Behebung eines|\n"
        "|**Nr.**|**Aktion**|**Frist**|**Hinweis/Bemerkung**|\n"
        "|---|---|---|---|\n"
        "||Zuordnung des LFA|09:00 Uhr des 1. WT nach dem ÜT von Nr. 1.|Abmeldeversäumnisses des LFA.|\n",
    ),
    Page(
        21,
        "|**Nr.**| **Aktion**|**Frist**|**Hinweis/Bemerkung**|\n"
        "|---|---|---|---|\n"
        "||||Hinweis: Verstreicht die Frist, ohne dass eine Antwort beim NB eingeht, gilt dies als Bestätigung nach Fall a).|\n"
        "|5|Zuordnung des LFN|Unverzüglich, jedoch spätester ÜZ ist 11:00 Uhr des 1. WT nach dem ÜT von Nr. 1.|Der NB stimmt der Anmeldung zu.|\n"
        "\nText nach der Tabelle.\n",
    ),
]


def _chunk_with(chunks, text):
    (chunk,) = [c for c in chunks if text in c.page_content]
    return chunk


def test_process_table_row_is_reassembled_into_one_chunk():
    chunks = chunk_document(DOC, PROCESS_TABLE_PAGES, count_tokens=words)
    row4 = _chunk_with(chunks, "gilt dies als Bestätigung")
    assert "Nr. 4 · Antwort auf Anfrage zur Beendigung der Zuordnung des LFA" in row4.page_content
    assert "Frist: Unverzüglich, jedoch spätester ÜZ ist 09:00 Uhr des 1. WT nach dem ÜT von Nr. 1." in row4.page_content
    assert "Die Anfrage dient der Behebung eines Abmeldeversäumnisses des LFA." in row4.page_content
    assert "11:00" not in row4.page_content  # Nr. 5 is its own chunk
    assert "**Nr.**" not in row4.page_content  # repeated headers are dropped


def test_each_process_row_is_its_own_chunk_with_the_page_of_its_first_line():
    chunks = chunk_document(DOC, PROCESS_TABLE_PAGES, count_tokens=words)
    row3 = _chunk_with(chunks, "Nr. 3 ·")
    assert "Hinweis: Die Anfrage ist auch dann zu versenden." in row3.page_content
    assert row3.metadata["page"] == 20
    assert _chunk_with(chunks, "Nr. 4 ·").metadata["page"] == 20
    assert _chunk_with(chunks, "Nr. 5 ·").metadata["page"] == 21
    assert all(c.page_content.startswith("GPKE Teil 2 › 2.1.2 SD: Lieferbeginn\n\n") for c in chunks)
    assert [c.metadata["chunk_id"] for c in chunks] == [f"gpke-teil2.pdf:{n:05d}" for n in range(len(chunks))]


def test_prose_around_a_process_table_is_kept():
    chunks = chunk_document(DOC, PROCESS_TABLE_PAGES, count_tokens=words)
    assert _chunk_with(chunks, "Einleitender Satz vor der Tabelle.").metadata["page"] == 20
    assert _chunk_with(chunks, "Text nach der Tabelle.").metadata["page"] == 21


def test_process_header_with_an_empty_cell_still_maps_the_columns():
    page = Page(
        5,
        "# Sperren\n|Nr.|Aktion||Frist|Hinweis/Bemerkung|\n|---|---|---|---|---|\n"
        "|1|Sperrauftrag||12. WT vor dem Sperrtermin.|Der LF beauftragt den NB.|\n",
    )
    (c,) = chunk_document(DOC, [page], count_tokens=words)
    assert "Nr. 1 · Sperrauftrag · Frist: 12. WT vor dem Sperrtermin." in c.page_content
    assert c.page_content.rstrip().endswith("Der LF beauftragt den NB.")


def test_long_process_row_repeats_the_row_prefix_in_every_piece():
    hinweis = "Der LFA prüft den Sachverhalt sorgfältig. " * 150
    page = Page(
        1,
        "# Tabelle\n|Nr.|Aktion|Frist|Hinweis/Bemerkung|\n|---|---|---|---|\n"
        f"|4|Antwort|09:00 Uhr|{hinweis}|\n||||Verstreicht die Frist, gilt dies als Bestätigung.|\n",
    )
    chunks = chunk_document(DOC, [page], count_tokens=words)
    assert len(chunks) > 1
    assert all("Nr. 4 · Antwort · Frist: 09:00 Uhr" in c.page_content for c in chunks)
    assert all(words(c.page_content.split("\n\n", 1)[1]) <= CHUNK_TOKENS for c in chunks)
    assert "gilt dies als Bestätigung" in chunks[-1].page_content


def test_non_process_tables_are_chunked_as_before():
    text = "# 8.5 Segmente\n|Zähler|Nr|Bez|Name|\n|---|---|---|---|\n|0010|1|UNH|Nachrichtenkopf|\n||||Fortsetzung|\n"
    (c,) = chunk_document(DOC, [Page(1, text)], count_tokens=words)
    assert "|Zähler|Nr|Bez|Name|" in c.page_content
    assert "||||Fortsetzung|" in c.page_content


def test_separator_after_a_row_does_not_end_the_process_table():
    """MaBiS: pymupdf4llm puts a |---| line after an ordinary row at page breaks."""
    page = Page(
        29,
        "# Abmeldung BG\n|**Nr.**|**Aktion**|**Frist**|**Hinweis/Bemerkung**|\n|---|---|---|---|\n"
        "|1|Abmeldung eines BG|4 Monate|Der NB meldet ein BG ab.|\n"
        "||||Die messtechnischen Voraussetzungen sind vereinbart.|\n|---|---|---|---|\n"
        "|2|Bestätigung|3 Monate|Der BIKO antwortet.|\n",
    )
    chunks = chunk_document(DOC, [page], count_tokens=words)
    assert len(chunks) == 2
    assert "Die messtechnischen Voraussetzungen sind vereinbart." in _chunk_with(chunks, "Nr. 1 ·").page_content
    assert "Der BIKO antwortet." in _chunk_with(chunks, "Nr. 2 ·").page_content


def test_chunker_version_changed_so_process_tables_are_reindexed():
    from src.rag.chunking import CHUNKER_VERSION

    assert int(CHUNKER_VERSION) >= 6


def test_long_deadline_cell_is_kept_in_full():
    """GPKE Nr. 1: the EEG rule fills the start of the Frist cell; the regular deadline follows it."""
    frist = "Bei EEG-Marktlokationen gilt: Unverzüglich nach Vorliegen des Anmeldegrundes. " * 6 + (
        "Bei allen anderen Marktlokationen: spätestens am Tag vor dem letzten WT vor dem Zuordnungsbeginn."
    )
    page = Page(
        18,
        "# Lieferbeginn\n|Nr.|Aktion|Frist|Hinweis/Bemerkung|\n|---|---|---|---|\n"
        f"|1|Anmeldung|{frist}|Der LFN meldet an.|\n",
    )
    chunks = chunk_document(DOC, [page], count_tokens=words)
    text = " ".join(c.page_content for c in chunks)
    assert "spätestens am Tag vor dem letzten WT vor dem Zuordnungsbeginn." in text
    assert "Der LFN meldet an." in text
    assert all(c.page_content.split("\n\n", 1)[1].startswith("Nr. 1 · Anmeldung") for c in chunks)
