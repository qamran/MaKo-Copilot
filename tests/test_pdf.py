import pymupdf

from src.rag.pdf import Page, pdf_to_pages, strip_repeated_lines


def test_pdf_to_pages_numbers_pages_from_one(tmp_path):
    path = tmp_path / "sample.pdf"
    doc = pymupdf.open()
    for text in ["Erste Seite über die Marktlokation", "Zweite Seite über die Messlokation"]:
        page = doc.new_page()
        page.insert_text((72, 72), text, fontsize=11)
    doc.save(path)

    pages = pdf_to_pages(path)

    assert [p.number for p in pages] == [1, 2]
    assert "Marktlokation" in pages[0].markdown
    assert "Messlokation" in pages[1].markdown


def pages_with(*bodies: str) -> list[Page]:
    return [Page(i, body) for i, body in enumerate(bodies, start=1)]


def test_strips_header_and_footer_with_changing_page_numbers():
    pages = pages_with(
        "BK6-24-174 GPKE Teil 2\nText eins\nSeite 1 von 3",
        "BK6-24-174 GPKE Teil 2\nText zwei\nSeite 2 von 3",
        "BK6-24-174 GPKE Teil 2\nText drei\nSeite 3 von 3",
    )
    cleaned = strip_repeated_lines(pages)
    assert [p.markdown for p in cleaned] == ["Text eins", "Text zwei", "Text drei"]


def test_keeps_repeated_table_rows_and_headings():
    table_head = "| Segment | Bezeichnung |\n|---|---|"
    pages = pages_with(
        f"# Segmentlayout\n{table_head}\n| UNH | Nachrichtenkopf |",
        f"# Segmentlayout\n{table_head}\n| BGM | Beginn der Nachricht |",
        f"# Segmentlayout\n{table_head}\n| DTM | Datum |",
    )
    cleaned = strip_repeated_lines(pages)
    assert cleaned == pages


def test_short_documents_are_left_alone():
    pages = pages_with("Kopf\nA", "Kopf\nB")
    assert strip_repeated_lines(pages) == pages


def test_html_markup_from_the_pdf_converter_is_removed():
    """#46: pymupdf4llm leaves <br>, <mark>, <sup> and <u> in the Markdown (shown in Fundstellen, wastes e5 tokens)."""
    from src.rag.pdf import clean_markup

    raw = "|ID der<br>Messlokation|<mark>MP-ID des LF</mark>|\nCodes<sup>1</sup> und <u>Pflicht</u><BR/>Ende"
    assert clean_markup(raw) == "|ID der Messlokation|MP-ID des LF|\nCodes1 und Pflicht Ende"


def test_comparison_signs_in_text_survive_the_cleanup():
    from src.rag.pdf import clean_markup

    assert clean_markup("Werte < 5 und > 2, Pfeil -> weiter") == "Werte < 5 und > 2, Pfeil -> weiter"


def test_chunker_version_changed_so_old_chunks_are_reindexed():
    from src.rag.chunking import CHUNKER_VERSION

    assert int(CHUNKER_VERSION) >= 4


def test_words_hyphenated_at_a_cell_line_break_are_joined():
    """#50: 'Verpflichtungs-<br>anfrage' became 'Verpflichtungs- anfrage', which BM25 and e5 could not match."""
    from src.rag.pdf import clean_markup

    assert clean_markup("|Geräteübernahme-<br>angebot|Verpflicht-<br/>ungsanfrage|") == "|Geräteübernahmeangebot|Verpflichtungsanfrage|"


def test_hyphenated_compounds_keep_their_hyphen_without_the_break():
    from src.rag.pdf import clean_markup

    assert clean_markup("UTILMD-<br>Nachrichtenbeschreibung, Marktlokations-<br>ID, AN-<br>Wechsels") == (
        "UTILMD-Nachrichtenbeschreibung, Marktlokations-ID, AN-Wechsels"
    )


def test_coordinated_compounds_keep_hyphen_and_space():
    from src.rag.pdf import clean_markup

    assert clean_markup("Ein-<br>und Ausspeisung, Strom-<br>oder Gas, Kauf-<br>bzw. Mietvertrag, Mess-<br>sowie Zählwerte") == (
        "Ein- und Ausspeisung, Strom- oder Gas, Kauf- bzw. Mietvertrag, Mess- sowie Zählwerte"
    )


def test_chunker_version_7_reindexes_the_joined_words():
    from src.rag.chunking import CHUNKER_VERSION

    assert int(CHUNKER_VERSION) >= 7
