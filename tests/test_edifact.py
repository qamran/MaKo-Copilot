from pathlib import Path

import pytest

from src.tools.common import ToolRecord
from src.tools.edifact import analyse, explain_edifact, tokenize

FIXTURES = Path(__file__).parent / "fixtures" / "edifact"
DEMO = Path(__file__).parent.parent / "data" / "demo"


def read(path):
    return path.read_text(encoding="latin-1")  # UNOC = ISO-8859-1; the demo files are ASCII


def errors(result):
    return [f["text"] for f in result["findings"] if f["severity"] == "error"]


def test_tokenizer_handles_release_characters_and_line_breaks():
    _, segments, rest = tokenize("UNH+1+APERAK:D:07B:UN:2.2'\nDTM+137:202610010700?+00:303'\n")
    assert [s.tag for s in segments] == ["UNH", "DTM"]
    assert segments[1].elements[0] == ["137", "202610010700+00", "303"]
    assert rest == ""


def test_una_sets_custom_delimiters():
    delimiters, segments, _ = tokenize("UNA|*,! #UNH*1*MSCONS|D|04B|UN|2.5#QTY*220|12,5#")
    assert delimiters.segment == "#" and delimiters.element == "*"
    assert segments[1].elements[0] == ["220", "12,5"]


def test_valid_fixtures_parse_cleanly():
    for name, kind, version in [
        ("utilmd_55001_lieferbeginn.edi", "UTILMD", "S2.2"),
        ("mscons_13002_release_2_5.edi", "MSCONS", "2.5"),
        ("aperak_29001_verarbeitbarkeitsfehler.edi", "APERAK", "2.2"),
    ]:
        result = analyse(read(FIXTURES / name))
        assert (result["message_type"], result["version"]) == (kind, version), name
        if name.startswith("mscons"):
            # The fixture's synthetic DVGW MP-ID 9807317000007 fails the BDEW check (expected 9);
            # reporting it is correct behaviour (verified by hand on 2026-10-13).
            assert errors(result) == ["9807317000007: check digit is 7, expected 9"], name
        else:
            assert errors(result) == [], name


def test_aperak_details_are_extracted():
    result = analyse(read(FIXTURES / "aperak_29001_verarbeitbarkeitsfehler.edi"))
    assert result["aperak"]["error_codes"] == ["Z10"]
    assert result["aperak"]["references"]["ACE"] == "00055001"


def test_wrong_unt_count_is_an_error():
    result = analyse(read(DEMO / "mscons_falsche_segmentanzahl.edi"))
    assert any("UNT says 14" in e and "15" in e for e in errors(result))


def test_mismatched_references_are_errors():
    text = read(FIXTURES / "utilmd_55001_lieferbeginn.edi").replace("UNZ+1+00001", "UNZ+1+99999").replace("UNT+23+00001", "UNT+23+00002")
    found = " ".join(errors(analyse(text)))
    assert "UNZ" in found and "UNT" in found


def test_dtm_checks():
    base = read(FIXTURES / "aperak_29001_verarbeitbarkeitsfehler.edi")
    legacy = analyse(base.replace("DTM+137:202610010700?+00:303", "DTM+137:201610010700:203"))
    assert any(f["severity"] == "warning" and "203" in f["text"] for f in legacy["findings"])
    broken = analyse(base.replace("DTM+137:202610010700?+00:303", "DTM+137:2026-10-01:303"))
    assert any("303" in e for e in errors(broken))


def test_invalid_malo_inside_the_message_is_reported():
    text = read(FIXTURES / "utilmd_55001_lieferbeginn.edi").replace("LOC+Z16+51238696781", "LOC+Z16+51238696782")
    assert any("51238696782" in e and "expected 1" in e for e in errors(analyse(text)))


def test_missing_final_terminator_is_reported():
    text = read(FIXTURES / "aperak_29001_verarbeitbarkeitsfehler.edi").rstrip().rstrip("'")
    assert any("terminator" in f["text"] for f in analyse(text)["findings"])


def test_segments_get_labels():
    result = analyse(read(DEMO / "utilmd_lieferbeginn.edi"))
    labels = {s["tag"]: s["label"] for s in result["segments"]}
    assert labels["UNH"] and labels["LOC"] and labels["NAD"]
    assert result["pruefidentifikator"] == "55001"


def test_not_edifact_raises_and_the_tool_reports_it():
    with pytest.raises(ValueError, match="EDIFACT"):
        analyse("Hallo, wie geht es?")
    message = explain_edifact.invoke({"name": "explain_edifact", "args": {"message": "Hallo"}, "id": "1", "type": "tool_call"})
    assert not message.artifact.ok and "EDIFACT" in message.content


def test_tool_content_points_the_agent_to_search_kb_for_error_codes():
    message = explain_edifact.invoke({"name": "explain_edifact", "args": {"message": read(DEMO / "aperak_z29_ablehnung.edi")}, "id": "1", "type": "tool_call"})
    assert isinstance(message.artifact, ToolRecord) and message.artifact.ok
    assert "Z29" in message.content and "search_kb" in message.content
    assert message.content.startswith("<nachricht>") and message.content.rstrip().endswith("</nachricht>")
