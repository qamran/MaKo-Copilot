from src.tools.common import ToolRecord
from src.tools.ids import ascii_check_digit, check_id, gln_check_digit, lok_waggon_check_digit, validate_id


def test_official_examples():
    assert lok_waggon_check_digit("4137355924") == 1  # BDEW AWH §8.1 — not Luhn
    assert ascii_check_digit("A113735592") == 5  # BDEW AWH §8.2
    assert gln_check_digit("401234500002") == 3  # GS1


def test_valid_malo_reports_type_and_issuer():
    r = check_id("41373559241")
    assert r.valid and r.id_type.startswith("MaLo-ID") and r.issuer == "BDEW"
    assert check_id("12345678905").issuer == "DVGW"


def test_wrong_check_digit_names_the_expected_one():
    r = check_id("41373559242")
    assert not r.valid
    assert r.expected_check_digit == 1
    assert "expected 1" in r.reason


def test_input_is_normalised():
    assert check_id(" 4137 3559 241 ").valid
    assert check_id("a1137355925").id == "A1137355925"


def test_mp_id_is_not_mistaken_for_a_gln():
    assert check_id("9907317000007").id_type.startswith("MP-ID")
    assert check_id("9907317000007").valid
    assert check_id("4012345000023").id_type.startswith("GLN")
    assert not check_id("4012345000024").valid


def test_eleven_character_ids_by_type_letter():
    assert check_id("A1137355925").valid and check_id("A1137355925").id_type.startswith("Ressourcen-ID")
    assert not check_id("A1137355926").valid
    body = "E123456789"
    assert check_id(body + str(ascii_check_digit(body))).id_type.startswith("NeLo-ID")
    paket = "P9ABCDEF12"
    assert check_id(paket + str(ascii_check_digit(paket))).id_type == "Paket-ID"


def test_melo_is_checked_by_length_and_characters_only():
    r = check_id("DE0000000000000000000000000013002")
    assert r.valid and r.id_type.startswith("MeLo-ID")
    assert "not verified" in r.reason
    assert not check_id("DE00000000000000000000000000130-2").valid


def test_unknown_and_empty_input():
    assert "unknown format" in check_id("123").reason
    assert not check_id("").valid


def test_tool_returns_text_and_a_record():
    message = validate_id.invoke({"name": "validate_id", "args": {"identifier": "41373559242"}, "id": "1", "type": "tool_call"})
    assert "expected 1" in message.content
    assert isinstance(message.artifact, ToolRecord)
    assert message.artifact.tool == "validate_id" and message.artifact.output["valid"] is False


def test_unicode_digits_are_not_accepted_as_ascii():
    """Review finding: \\d matched fullwidth digits."""
    r = check_id("4137355924\uff11")  # fullwidth 1
    assert r.id == "41373559241" and r.valid  # NFKC-normalised to ASCII before checking


def test_malo_starting_with_zero_gets_a_specific_reason():
    assert "1–9" in check_id("01373559241").reason
