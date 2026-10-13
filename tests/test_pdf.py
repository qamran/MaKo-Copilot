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
