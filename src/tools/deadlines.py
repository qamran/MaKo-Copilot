"""Process deadlines of GPKE and WiM (BK6-24-174) as a rule table.

Rows and test cases come from docs/research/2026-10-13-1552-deadline-verification.md; every row was read from the
determination's page image and cross-checked with hupe1980/mako crates/mako-fristen (shape names follow it).
"""

from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
from typing import Literal

from langchain_core.tools import tool
from pydantic import BaseModel, Field

from src.tools.common import ToolRecord
from src.tools.mako_calendar import add_werktage, non_werktage_between, sub_werktage

WIM = "BNetzA BK6-24-174, WiM Teil 1 (Lesefassung)"
GPKE = "BNetzA BK6-24-174, GPKE Teil 2 (Lesefassung)"
SUPPORTED_YEARS = range(2025, 2036)


@dataclass(frozen=True)
class Rule:
    key: str
    label: str
    anchor: str
    shape: str  # werktage_before | werktage_after | korridor | window_before | tag_vor_letztem_werktag | werktag_at
    n: int = 0
    m: int = 0
    time: str = ""
    source: str = ""


RULES: dict[str, Rule] = {
    r.key: r
    for r in [
        Rule("wim.anmeldung", "WiM: Anmeldung MSBN → NB (Beginn Nr. 1)", "gewünschter Zuordnungsbeginn", "werktage_before", 15, source=f"{WIM}, S. 23"),
        Rule("wim.anmeldung.erstmalig", "WiM: Anmeldung bei erstmaliger Einrichtung des Messstellenbetriebs", "gewünschter Zuordnungsbeginn", "werktage_before", 7, source=f"{WIM}, S. 24"),
        Rule("wim.anmeldung.antwort", "WiM: Antwort NB auf die Anmeldung (Beginn Nr. 2)", "ÜT der Anmeldung", "werktage_after", 5, source=f"{WIM}, S. 24"),
        Rule("wim.korridor", "WiM: Realisierungskorridor Geräteübernahme/-wechsel (Beginn Nr. 5/6)", "bestätigter Zuordnungsbeginn", "korridor", 9, source=f"{WIM}, S. 26–27, 50"),
        Rule("wim.gesamtvorgang", "WiM: Mitteilung über den Gesamtvorgang (Beginn Nr. 7)", "bestätigter Zuordnungsbeginn", "werktage_after", 10, source=f"{WIM}, S. 28"),
        Rule("wim.gesamtvorgang.antwort", "WiM: Antwort NB auf die Mitteilung Gesamtvorgang (Beginn Nr. 8)", "ÜT der Mitteilung (Nr. 7)", "werktage_after", 1, source=f"{WIM}, S. 28"),
        Rule("wim.scheitern", "WiM: Information des NB über das Scheitern (Beginn Nr. 16)", "bestätigter Zuordnungsbeginn", "werktage_after", 11, source=f"{WIM}, S. 30"),
        Rule("wim.kuendigung.antwort", "WiM: Antwort MSBA auf die Kündigung (Kündigung Nr. 2)", "ÜT der Kündigung", "werktage_after", 3, source=f"{WIM}, S. 20"),
        Rule("wim.abmeldung", "WiM: Abmeldung MSB → NB (Ende Nr. 1, nicht bei Außerbetriebnahme)", "gewünschtes Zuordnungsende", "werktage_before", 20, source=f"{WIM}, S. 31"),
        Rule("wim.abmeldung.antwort", "WiM: Antwort NB auf die Abmeldung (Ende Nr. 2)", "ÜT der Abmeldung", "werktage_after", 7, source=f"{WIM}, S. 32"),
        Rule("wim.verpflichtungsanfrage", "WiM: Verpflichtungsanfrage NB → gMSB (Ende Nr. 3)", "vorläufig bestätigtes Zuordnungsende", "window_before", 8, 5, source=f"{WIM}, S. 34"),
        Rule("wim.verpflichtungsanfrage.antwort", "WiM: Folgeschritte der Verpflichtungsanfrage (Ende Nr. 4–6)", "ÜT des vorherigen Schritts", "werktage_after", 1, source=f"{WIM}, S. 34–35"),
        Rule("wim.geraeteuebernahme.angebot", "WiM: Angebot zur Geräteübernahme (Nr. 2)", "ÜT der Anfrage (Nr. 1)", "werktage_after", 4, source=f"{WIM}, S. 50"),
        Rule("wim.geraeteuebernahme.bestellung", "WiM: Bestellung der Geräteübernahme (Nr. 3)", "ÜT des Angebots (Nr. 2)", "werktage_after", 3, source=f"{WIM}, S. 50"),
        Rule("wim.geraeteuebernahme.bestaetigung", "WiM: Bestätigung der Geräteübernahme (Nr. 4)", "ÜT der Bestellung (Nr. 3)", "werktage_after", 2, source=f"{WIM}, S. 50"),
        Rule("gpke.anmeldung", "GPKE: Anmeldung Lieferbeginn LFN → NB (Nr. 1, nicht EEG)", "Zuordnungsbeginn", "tag_vor_letztem_werktag", source=f"{GPKE}, S. 18"),
        Rule("gpke.lieferbeginn.info_lfn", "GPKE: Information des LFN über eine bestehende Zuordnung (Lieferbeginn Nr. 2)", "ÜT der Anmeldung", "werktag_at", 1, time="07:00", source=f"{GPKE}, S. 20"),
        Rule("gpke.lieferbeginn.antwort_lfa", "GPKE: Antwort LFA auf die Beendigung der Zuordnung (Lieferbeginn Nr. 4; Schweigen = Zustimmung)", "ÜT der Anmeldung", "werktag_at", 1, time="09:00", source=f"{GPKE}, S. 20–21"),
        Rule("gpke.lieferbeginn.antwort_nb", "GPKE: Bestätigung/Ablehnung des NB (Lieferbeginn Nr. 5/6)", "ÜT der Anmeldung", "werktag_at", 1, time="11:00", source=f"{GPKE}, S. 22"),
        Rule("gpke.lieferbeginn.ende_lfa", "GPKE: Beendigung der Zuordnung des LFA durch den NB (Lieferbeginn Nr. 10)", "ÜT der Anmeldung", "werktag_at", 1, time="12:00", source=f"{GPKE}, S. 23"),
        Rule("gpke.abmeldung", "GPKE: Abmeldung LF → NB (Lieferende Nr. 1, nicht EEG)", "Zuordnungsende", "tag_vor_letztem_werktag", source=f"{GPKE}, S. 56"),
        Rule("gpke.abmeldung.antwort_nb", "GPKE: Bestätigung/Ablehnung des NB auf die Abmeldung (Lieferende Nr. 2/3)", "ÜT der Abmeldung", "werktag_at", 1, time="06:00", source=f"{GPKE}, S. 56"),
        Rule("gpke.lieferende_nb.antwort_lf", "GPKE: Antwort LF auf die Abmeldung durch den NB (Lieferende NB → LF Nr. 2)", "ÜT der Abmeldung durch den NB", "werktag_at", 1, time="05:00", source=f"{GPKE}, S. 62"),
    ]
}

_WEEKDAYS = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"]


def _de(day: date) -> str:
    return f"{_WEEKDAYS[day.weekday()]} {day:%d.%m.%Y}"


@dataclass(frozen=True)
class Deadline:
    rule: str
    label: str
    anchor: str
    anchor_date: str
    earliest: str | None
    latest: str
    text: str
    skipped: list[str] = field(default_factory=list)
    source: str = ""


def compute(key: str, anchor_date: date) -> Deadline:
    rule = RULES[key]
    earliest: date | None = None
    if rule.shape == "werktage_before":
        latest = sub_werktage(anchor_date, rule.n)
        text = f"Spätester ÜT: {_de(latest)} ({rule.n}. Werktag vor {_de(anchor_date)})"
    elif rule.shape == "werktage_after":
        latest = add_werktage(anchor_date, rule.n)
        text = f"Spätester ÜT: {_de(latest)} ({rule.n}. Werktag nach {_de(anchor_date)})"
    elif rule.shape == "korridor":
        earliest, latest = sub_werktage(anchor_date, rule.n), add_werktage(anchor_date, rule.n)
        text = f"Zulässig von {_de(earliest)} bis {_de(latest)} (jeweils einschließlich; ±{rule.n} Werktage um {_de(anchor_date)})"
    elif rule.shape == "window_before":
        earliest, latest = sub_werktage(anchor_date, rule.n), sub_werktage(anchor_date, rule.m)
        text = f"Frühester ÜT: {_de(earliest)}, spätester ÜT: {_de(latest)} ({rule.n}. bis {rule.m}. Werktag vor {_de(anchor_date)})"
    elif rule.shape == "tag_vor_letztem_werktag":
        last_werktag = sub_werktage(anchor_date, 1)
        latest = last_werktag - timedelta(days=1)
        text = f"Spätester ÜT: {_de(latest)} (Tag vor dem letzten Werktag {_de(last_werktag)} vor {_de(anchor_date)}; kann ein Nicht-Werktag sein)"
    elif rule.shape == "werktag_at":
        day = add_werktage(anchor_date, rule.n)
        text = f"Spätester ÜZ: {_de(day)}, {rule.time} Uhr deutscher Zeit ({rule.n}. Werktag nach dem ÜT {_de(anchor_date)})"
        skipped = [f"{_de(d)}: {reason}" for d, reason in non_werktage_between(anchor_date + timedelta(days=1), day)]
        return Deadline(key, rule.label, rule.anchor, anchor_date.isoformat(), None, f"{day.isoformat()}T{rule.time}", text, skipped, rule.source)
    else:
        raise ValueError(f"unknown rule shape {rule.shape!r}")
    span_start = min(d for d in (earliest, latest, anchor_date) if d is not None)
    span_end = max(d for d in (earliest, latest, anchor_date) if d is not None)
    ends = {anchor_date, latest, earliest}
    skipped = [f"{_de(d)}: {reason}" for d, reason in non_werktage_between(span_start, span_end) if d not in ends]
    return Deadline(key, rule.label, rule.anchor, anchor_date.isoformat(), earliest.isoformat() if earliest else None, latest.isoformat(), text, skipped, rule.source)


RuleKey = Literal[tuple(RULES)]


class CalcDeadlineArgs(BaseModel):
    rule: RuleKey = Field(description="Which deadline. One of:\n" + "\n".join(f"- {r.key}: {r.label} (anchor: {r.anchor})" for r in RULES.values()))
    anchor_date: date = Field(description="The anchor date named in the rule (e.g. the Zuordnungsbeginn or the ÜT of the previous step), as YYYY-MM-DD.")


@tool(args_schema=CalcDeadlineArgs, response_format="content_and_artifact")
def calc_deadline(rule: str, anchor_date: date) -> tuple[str, ToolRecord]:
    """Compute a GPKE or WiM process deadline (electricity, non-EEG) on the MaKo Werktag calendar. Covers only the listed rules; EEG variants, gas processes, Neuanlage and Ersatz-/Grundversorgung are NOT covered — say so instead of using a different rule. Always use this instead of counting Werktage yourself."""
    request = {"rule": rule, "anchor_date": anchor_date.isoformat()}
    if anchor_date.year not in SUPPORTED_YEARS:
        message = f"Error: the verified rules apply from 2025 (BK6-24-174); {anchor_date.year} is outside 2025–2035."
        return message, ToolRecord("calc_deadline", request, message, ok=False)
    result = compute(rule, anchor_date)
    lines = [result.label, result.text]
    if result.skipped:
        lines.append("Übersprungene Nicht-Werktage: " + "; ".join(result.skipped))
    lines.append(f"Quelle: {result.source}")
    lines.append(
        "Annahmen: ÜT/ÜZ = Tag bzw. Zeitpunkt des Empfangs laut positiver AS4-Empfangsbestätigung; "
        "Werktage ohne Samstag, Sonntag, 24.12., 31.12. und Feiertage aller Bundesländer "
        "(stadtweite Feiertage wie das Augsburger Friedensfest zählen nicht)."
    )
    return "\n".join(lines), ToolRecord("calc_deadline", request, asdict(result))
