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
