"""Format and check-digit checks for German market-communication identifiers."""

import re
import unicodedata
from dataclasses import asdict, dataclass

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from src.tools.common import ToolRecord

SOURCE = "BDEW-Anwendungshilfe „Identifikatoren in der Marktkommunikation“ v1.2 (07.02.2025), §3–§8"
MELO_SOURCE = "Allgemeine Festlegungen 6.1d §2.19 and EBD 4.3 (33 characters); structure per VDE-AR-N 4400 (not checked)"
GLN_SOURCE = "GS1 General Specifications, GLN check digit"
_ELEVEN = {
    "A": "Ressourcen-ID (Cluster Ressource)",
    "B": "Ressourcen-ID (Steuergruppe)",
    "C": "SR-ID (steuerbare Ressource)",
    "D": "TR-ID (technische Ressource)",
    "E": "NeLo-ID (Netzlokation)",
    "F": "NeBe-ID (Netzbereich)",
}


@dataclass(frozen=True)
class IdCheck:
    id: str
    id_type: str | None
    valid: bool
    reason: str
    expected_check_digit: int | None = None
    issuer: str | None = None
    source: str = SOURCE


def lok_waggon_check_digit(body: str) -> int:
    """BDEW §8.1: odd-position sum + 2 × even-position sum; distance to the next multiple of 10. Not Luhn."""
    odd = sum(int(c) for c in body[0::2])
    even = sum(int(c) for c in body[1::2])
    return (10 - (odd + 2 * even) % 10) % 10


def ascii_check_digit(body: str) -> int:
    """BDEW §8.2: as §8.1, with letters replaced by their ASCII values."""
    values = [ord(c) if c.isalpha() else int(c) for c in body]
    return (10 - (sum(values[0::2]) + 2 * sum(values[1::2])) % 10) % 10


def gln_check_digit(body: str) -> int:
    """GS1: weights 3, 1, 3, … from the rightmost data digit."""
    total = sum(int(c) * (3 if i % 2 == 0 else 1) for i, c in enumerate(reversed(body)))
    return (10 - total % 10) % 10


def _with_check_digit(value: str, id_type: str, expected: int, issuer: str, source: str = SOURCE) -> IdCheck:
    actual = int(value[-1])
    if actual == expected:
        return IdCheck(value, id_type, True, "format and check digit are correct", expected, issuer, source)
    return IdCheck(value, id_type, False, f"check digit is {actual}, expected {expected}", expected, issuer, source)


def check_id(raw: str) -> IdCheck:
    # NFKC turns fullwidth or other Unicode digits into ASCII; only ASCII patterns below.
    value = re.sub(r"\s+", "", unicodedata.normalize("NFKC", raw or "")).upper()
    if not value:
        return IdCheck(value, None, False, "empty input")
    if re.fullmatch(r"[1-9]\d{10}", value, re.ASCII):
        issuer = "BDEW" if value[0] in "456789" else "DVGW"
        return _with_check_digit(value, "MaLo-ID (Marktlokation)", lok_waggon_check_digit(value[:10]), issuer)
    if re.fullmatch(r"9[89]\d{11}", value):
        issuer = "BDEW (Strom)" if value[1] == "9" else "DVGW (Gas)"
        return _with_check_digit(value, "MP-ID (BDEW/DVGW-Codenummer)", lok_waggon_check_digit(value[:12]), issuer)
    if re.fullmatch(r"\d{13}", value):
        return _with_check_digit(value, "GLN (GS1)", gln_check_digit(value[:12]), "GS1", GLN_SOURCE)
    if re.fullmatch(r"P9[0-9A-Z]{8}\d", value):
        return _with_check_digit(value, "Paket-ID", ascii_check_digit(value[:10]), "BDEW")
    if re.fullmatch(r"[A-F][0-9A-Z]{9}\d", value):
        return _with_check_digit(value, _ELEVEN[value[0]], ascii_check_digit(value[:10]), "BDEW")
    if len(value) == 33:
        if re.fullmatch(r"[0-9A-Z]{33}", value):
            reason = "33 letters and digits; internal structure and check digit are not verified (VDE-AR-N 4400)"
            return IdCheck(value, "MeLo-ID (Zählpunktbezeichnung)", True, reason, source=MELO_SOURCE)
        return IdCheck(value, "MeLo-ID (Zählpunktbezeichnung)", False, "a MeLo-ID contains only letters and digits", source=MELO_SOURCE)
    if re.fullmatch(r"0\d{10}", value):
        return IdCheck(value, "MaLo-ID (Marktlokation)", False, "a MaLo-ID starts with 1–9 (BDEW 4–9, DVGW 1–3), not 0")
    return IdCheck(
        value, None, False,
        f"unknown format ({len(value)} characters): expected an 11-digit MaLo-ID, a 13-digit MP-ID or GLN, "
        "an 11-character NeLo/NeBe/TR/SR/Paket-ID, or a 33-character MeLo-ID",
    )


def render(result: IdCheck) -> str:
    lines = [f"ID: {result.id}", f"Type: {result.id_type or 'unknown'}", f"Valid: {'yes' if result.valid else 'no'} — {result.reason}"]
    if result.issuer:
        lines.append(f"Issuer: {result.issuer}")
    lines.append(f"Source: {result.source}")
    return "\n".join(lines)


class ValidateIdArgs(BaseModel):
    identifier: str = Field(
        max_length=100,
        description="The ID exactly as the user wrote it, e.g. 41373559241 (MaLo), 9907317000007 (MP-ID), "
        "E1234567890 (NeLo) or a 33-character MeLo-ID starting with DE."
    )


@tool(args_schema=ValidateIdArgs, response_format="content_and_artifact")
def validate_id(identifier: str) -> tuple[str, ToolRecord]:
    """Check the format and check digit of a German market-communication ID: MaLo-ID, MP-ID (BDEW/DVGW code), GLN, NeLo-ID, NeBe-ID, TR-ID, SR-ID, Paket-ID, or MeLo-ID (length and characters only). Always use this instead of computing a check digit yourself."""
    result = check_id(identifier)
    return render(result), ToolRecord("validate_id", {"identifier": identifier}, asdict(result))
