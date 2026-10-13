"""Parse and check pasted EDIFACT messages (UTILMD, MSCONS, APERAK).

The tool says *what* is in a message and whether its structure holds; which AHB rule applies, and what an
APERAK error code means, the agent looks up with search_kb (decision D5). Labels are generic UN/EDIFACT segment
names in our own words; no licensed AHB content is encoded here.
"""

import re
from dataclasses import asdict, dataclass
from typing import Literal

from langchain.tools import ToolRuntime
from langchain_core.tools import tool
from pydantic import BaseModel, Field

from src.tools.common import ToolRecord
from src.tools.ids import check_id

MAX_CHARS = 50_000
SUPPORTED = {"UTILMD", "MSCONS", "APERAK"}

SEGMENT_LABELS = {
    "UNA": "Trennzeichen-Vorgabe", "UNB": "Nutzdaten-Kopfsegment (Absender, Empfänger, Datenaustauschreferenz)",
    "UNH": "Nachrichten-Kopfsegment (Nachrichtentyp und -version)", "BGM": "Beginn der Nachricht",
    "DTM": "Datum/Uhrzeit/Zeitspanne", "RFF": "Referenz", "NAD": "Name und Adresse (Marktpartner)",
    "CTA": "Ansprechpartner", "COM": "Kommunikationsverbindung", "IDE": "Vorgangsidentifikation",
    "STS": "Status/Transaktionsgrund", "LOC": "Lokation (Markt- oder Messlokation)", "SEQ": "Folge/Segmentgruppe",
    "PIA": "Produktidentifikation (z. B. OBIS-Kennzahl)", "CCI": "Merkmal/Klasse", "CAV": "Merkmalswert",
    "QTY": "Menge", "LIN": "Position", "UNS": "Abschnittstrennung", "ERC": "Anwendungsfehler (APERAK-Fehlercode)",
    "FTX": "Freitext", "AGR": "Vereinbarung", "MEA": "Messwert/Maß", "MOA": "Geldbetrag", "TAX": "Steuer",
    "CUX": "Währung", "PRI": "Preis", "CNT": "Kontrollzahl", "UNT": "Nachrichten-Endsegment (Segmentanzahl)",
    "UNZ": "Nutzdaten-Endsegment (Anzahl Nachrichten, Datenaustauschreferenz)",
}
QUALIFIER_LABELS = {
    ("DTM", "137"): "Nachrichtendatum", ("DTM", "92"): "Beginn zum", ("DTM", "93"): "Ende zum",
    ("DTM", "163"): "Beginn Messperiode", ("DTM", "164"): "Ende Messperiode", ("DTM", "171"): "Referenzdatum",
    ("NAD", "MS"): "Absender", ("NAD", "MR"): "Empfänger", ("RFF", "Z13"): "Prüfidentifikator",
    ("RFF", "ACE"): "Referenz auf die bezogene Nachricht", ("RFF", "ACW"): "Referenz auf den Vorgang",
    ("LOC", "Z16"): "Marktlokation", ("LOC", "172"): "Messlokation",
}
_DTM_FORMATS = {"102": r"\d{8}", "303": r"\d{12}[+-]\d{2}"}
_ACCEPTED_DTM = {"102", "104", "106", "303", "304", "602", "610", "802", "Z01"}


@dataclass(frozen=True)
class Delimiters:
    component: str = ":"
    element: str = "+"
    decimal: str = "."
    release: str = "?"
    segment: str = "'"


@dataclass(frozen=True)
class Segment:
    index: int
    tag: str
    elements: list[list[str]]

    def value(self, element: int, component: int = 0) -> str:
        try:
            return self.elements[element][component]
        except IndexError:
            return ""


@dataclass(frozen=True)
class Finding:
    severity: Literal["error", "warning", "info"]
    segment: str
    text: str


def tokenize(text: str) -> tuple[Delimiters, list[Segment], str]:
    body = text.lstrip("﻿ \r\n\t")
    delimiters = Delimiters()
    if body.startswith("UNA") and len(body) >= 9:
        c, e, d, r, _reserved, s = body[3:9]
        delimiters = Delimiters(c, e, d, r, s)
        body = body[9:]
    segments: list[Segment] = []
    elements: list[list[str]] = []
    components: list[str] = []
    buffer: list[str] = []
    escaped = False
    for ch in body:
        if escaped:
            buffer.append(ch)
            escaped = False
        elif ch == delimiters.release and delimiters.release != " ":  # a space in UNA means "no release character"
            escaped = True
        elif ch == delimiters.component:
            components.append("".join(buffer))
            buffer = []
        elif ch == delimiters.element:
            components.append("".join(buffer))
            buffer = []
            elements.append(components)
            components = []
        elif ch == delimiters.segment:
            components.append("".join(buffer))
            buffer = []
            elements.append(components)
            components = []
            tag = elements[0][0].strip()
            if tag:
                segments.append(Segment(len(segments) + 1, tag, elements[1:]))
            elements = []
        elif ch in "\r\n" and not buffer and not components and not elements:
            continue  # line breaks between segments
        else:
            buffer.append(ch)
    # Anything after the last segment terminator, rebuilt for the error message.
    rest = "+".join(":".join(c) for c in [*elements, [*components, "".join(buffer)]]).strip(" +:\r\n")
    return delimiters, segments, rest


def _label(segment: Segment) -> str:
    label = SEGMENT_LABELS.get(segment.tag, "")
    qualifier = QUALIFIER_LABELS.get((segment.tag, segment.value(0)))
    return f"{label} — {qualifier}" if label and qualifier else label or qualifier or "(nicht im Wörterbuch)"


def _check_structure(segments: list[Segment], findings: list[Finding]) -> None:
    unb = next((s for s in segments if s.tag == "UNB"), None)
    unz = next((s for s in segments if s.tag == "UNZ"), None)
    headers = [s for s in segments if s.tag == "UNH"]
    if not headers:
        findings.append(Finding("error", "UNH", "no UNH segment: not a complete EDIFACT message"))
    for n, unh in enumerate(headers):
        next_unh = headers[n + 1].index if n + 1 < len(headers) else len(segments) + 1
        unt = next((s for s in segments if s.tag == "UNT" and unh.index < s.index < next_unh), None)
        if unt is None:
            findings.append(Finding("error", f"UNH #{unh.index}", "message has no UNT segment"))
            continue
        actual = unt.index - unh.index + 1
        stated = unt.value(0)
        if stated != str(actual):
            findings.append(Finding("error", f"UNT #{unt.index}", f"UNT says {stated} segments, the message has {actual} (UNH to UNT)"))
        if unt.value(1) != unh.value(0):
            findings.append(Finding("error", f"UNT #{unt.index}", f"UNT reference {unt.value(1)!r} does not match UNH reference {unh.value(0)!r}"))
    if unb and unz:
        if unz.value(1) != unb.value(4):
            findings.append(Finding("error", f"UNZ #{unz.index}", f"UNZ reference {unz.value(1)!r} does not match UNB reference {unb.value(4)!r}"))
        if unz.value(0) != str(len(headers)):
            findings.append(Finding("error", f"UNZ #{unz.index}", f"UNZ says {unz.value(0)} messages, the interchange has {len(headers)}"))
    elif headers:
        findings.append(Finding("warning", "UNB/UNZ", "interchange envelope (UNB … UNZ) is missing or incomplete"))


def _check_dates(segments: list[Segment], findings: list[Finding]) -> None:
    for s in (s for s in segments if s.tag == "DTM"):
        qualifier, value, fmt = s.value(0, 0), s.value(0, 1), s.value(0, 2)
        where = f"DTM #{s.index} ({qualifier})"
        if fmt == "203":
            findings.append(Finding("warning", where, "format 203 is legacy; current releases use 303 (CCYYMMDDHHMM with offset +00)"))
        elif fmt not in _ACCEPTED_DTM:
            findings.append(Finding("warning", where, f"unexpected date format code {fmt!r}"))
        elif fmt in _DTM_FORMATS and not re.fullmatch(_DTM_FORMATS[fmt], value):
            findings.append(Finding("error", where, f"value {value!r} does not match format {fmt}"))
        elif fmt == "303" and not value.endswith("+00"):
            findings.append(Finding("warning", where, f"time offset is {value[-3:]}; the rules expect UTC (+00)"))


def _check_line_breaks(segments: list[Segment], findings: list[Finding]) -> None:
    for s in segments:
        if any("\n" in c or "\r" in c for element in s.elements for c in element):
            findings.append(Finding("warning", f"{s.tag} #{s.index}", "line break inside a segment (copied with a hard wrap?); values may be split"))


def _check_ids(segments: list[Segment], findings: list[Finding]) -> None:
    for s in segments:
        if s.tag == "LOC" and s.value(0) in ("Z16", "172") or s.tag == "NAD" and s.value(0) in ("MS", "MR"):
            value = s.value(1)
            if not value:
                continue
            result = check_id(value)
            if not result.valid:
                findings.append(Finding("error", f"{s.tag} #{s.index} ({s.value(0)})", f"{value}: {result.reason}"))


def analyse(text: str) -> dict:
    if len(text) > MAX_CHARS:
        raise ValueError(f"message too long for EDIFACT analysis ({len(text)} > {MAX_CHARS} characters)")
    _, segments, rest = tokenize(text)
    if not any(s.tag in ("UNH", "UNB") for s in segments):
        raise ValueError("this does not look like an EDIFACT message (no UNB or UNH segment found)")
    findings: list[Finding] = []
    if rest:
        findings.append(Finding("error", "end", f"text after the last segment terminator: {rest[:40]!r} (missing final terminator?)"))
    unh = next((s for s in segments if s.tag == "UNH"), None)
    message_type = unh.value(1, 0) if unh else ""
    version = unh.value(1, 4) if unh else ""
    if message_type and message_type not in SUPPORTED:
        findings.append(Finding("info", "UNH", f"{message_type} is not one of {sorted(SUPPORTED)}; only generic checks were run"))
    _check_structure(segments, findings)
    _check_dates(segments, findings)
    _check_ids(segments, findings)
    _check_line_breaks(segments, findings)
    pruefi = next((s.value(0, 1) for s in segments if s.tag == "RFF" and s.value(0, 0) == "Z13"), "")
    aperak = None
    if message_type == "APERAK":
        aperak = {
            "error_codes": [s.value(0) for s in segments if s.tag == "ERC"],
            "texts": [s.value(3) for s in segments if s.tag == "FTX" and s.value(3)],
            "references": {s.value(0, 0): s.value(0, 1) for s in segments if s.tag == "RFF"},
        }
    return {
        "message_type": message_type,
        "version": version,
        "pruefidentifikator": pruefi,
        "segments": [
            {"index": s.index, "tag": s.tag, "label": _label(s), "values": " + ".join(":".join(c) for c in s.elements)}
            for s in segments
        ],
        "findings": [asdict(f) for f in findings],
        "aperak": aperak,
    }


_TAG = re.compile(r"<\s*/?\s*(nachricht|quelle)", re.IGNORECASE)


def render(result: dict) -> str:
    lines = [f"Message: {result['message_type'] or '?'} {result['version']}".rstrip()]
    if result["pruefidentifikator"]:
        lines.append(f"Prüfidentifikator: {result['pruefidentifikator']}")
    findings = result["findings"]
    lines.append("Findings: none" if not findings else "Findings:")
    lines += [f"- {f['severity']}: {f['segment']}: {f['text']}" for f in findings]
    if result["aperak"]:
        codes = ", ".join(result["aperak"]["error_codes"]) or "none"
        lines.append(f"APERAK error codes: {codes} — look up their meaning with search_kb (message_type APERAK, doc_type ahb).")
        lines += [f"APERAK text: {t}" for t in result["aperak"]["texts"]]
    lines.append("Segments:")
    lines += [f"{s['index']:>3} {s['tag']} {s['label']}: {s['values']}" for s in result["segments"]]
    body = _TAG.sub(lambda m: "[" + m.group(1), "\n".join(lines))
    return f"<nachricht>\n{body}\n</nachricht>"


_START = re.compile(r"UNA.{6}|UNB\+")


def extract_edifact(text: str) -> str | None:
    """The EDIFACT part of a chat message: from UNA/UNB to the last segment terminator."""
    match = _START.search(text or "")
    if not match:
        return None
    body = text[match.start():]
    terminator = body[8] if body.startswith("UNA") else "'"
    end = body.rfind(terminator)
    return body[: end + 1] if end > 0 else body


def _same(a: str, b: str) -> bool:
    return re.sub(r"\s+", "", a) == re.sub(r"\s+", "", b)


class ExplainEdifactArgs(BaseModel):
    message: str = Field(
        "",
        description="Leave empty when the user pasted the message in their latest question: the tool reads it from there "
        "exactly. Fill it only for a message that is not in the user's latest question.",
    )


@tool(args_schema=ExplainEdifactArgs, response_format="content_and_artifact")
def explain_edifact(message: str = "", runtime: ToolRuntime = None) -> tuple[str, ToolRecord]:
    """Parse a pasted EDIFACT message (UTILMD, MSCONS, APERAK): label every segment, check structure (UNT segment count, UNH/UNT and UNB/UNZ references), date formats and the IDs inside, and extract APERAK error codes. Reads the message from the user's latest question itself. Use search_kb afterwards to explain error codes or AHB rules."""
    user_message = getattr(getattr(runtime, "context", None), "user_message", "") if runtime is not None else ""
    pasted = extract_edifact(user_message)
    text, source = (pasted, "user message") if pasted else (message, "tool argument")
    request = {"source": source, "message_chars": len(text or "")}
    try:
        result = analyse(text or "")
    except ValueError as error:
        reply = f"Error: {error}"
        return reply, ToolRecord("explain_edifact", request, reply, ok=False)
    if pasted and message and not _same(message, pasted):
        result["findings"].append(asdict(Finding(
            "info", "input", "the model's copy of the message differed from the pasted text; the pasted text was analysed"
        )))
    return render(result), ToolRecord("explain_edifact", request, result)
