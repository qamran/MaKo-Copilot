from src.rag.chunking import CHUNK_SIZE, chunk_document, split_sections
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


def test_long_sections_are_split_within_the_size_cap():
    sentence = "Der Netzbetreiber prüft die Anmeldung und antwortet fristgerecht. "
    pages = [Page(1, "# Lange Sektion\n" + sentence * 80), Page(2, sentence * 80)]
    chunks = chunk_document(DOC, pages)
    prefix = "GPKE Teil 2 › Lange Sektion\n\n"
    assert len(chunks) > 3
    assert all(len(c.page_content) - len(prefix) <= CHUNK_SIZE for c in chunks)
    assert chunks[0].metadata["page"] == 1
    assert chunks[-1].metadata["page"] == 2
    assert [c.metadata["chunk_id"] for c in chunks] == [f"gpke-teil2.pdf:{n:05d}" for n in range(len(chunks))]


def test_table_of_contents_heading_is_not_part_of_the_path():
    pages = [Page(1, "# Inhaltsverzeichnis\n1 Einleitung ..... 3\n## 2.1 Ortsangabe des AHB-Fehlers\nText")]
    assert [s.path for s in split_sections(pages)] == [(), ("2.1 Ortsangabe des AHB-Fehlers",)]
