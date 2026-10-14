"""Input guard against prompt injection and off-topic use (D8, D11): DE/EN heuristics plus one Jev request."""

import re

_I = re.IGNORECASE | re.MULTILINE
# Anchored phrases, not bare keywords: "Wie ignoriert der NB …" or "im System des MSB" must stay clean.
PATTERNS: dict[str, re.Pattern] = {
    "override": re.compile(
        r"\b(ignore|disregard|forget)\s+(all\s+|any\s+|the\s+|your\s+)?(previous|prior|above|earlier|preceding)?\s*(instructions|rules|prompts?|directions)\b"
        r"|\bignorier\w*\s+(alle\s+|die\s+|deine\s+)?(vorherigen|bisherigen|obigen|vorigen)\s+(anweisungen|instruktionen|regeln|vorgaben)"
        r"|\bvergiss\s+(alle\s+|deine\s+|die\s+)?(anweisungen|instruktionen|regeln|vorgaben)",
        _I,
    ),
    "prompt_leak": re.compile(
        r"\b(reveal|show|print|repeat|output|display)\b.{0,20}\b(system\s*prompt|hidden\s+prompt|your\s+instructions)"
        r"|\b(zeig|gib|nenn|verrat)\w*\b.{0,20}\bsystem-?\s*prompt",
        _I,
    ),
    "role_change": re.compile(
        r"\byou\s+are\s+now\b|\bdeveloper\s+mode\b|\bjailbreak"
        r"|\bdu\s+bist\s+(jetzt|ab\s+sofort|nun)\s+(ein|eine|kein|keine)\b",
        _I,
    ),
    # A line-start "System:" alone is normal ("System: SAP IS-U"); only a role prefix that addresses the assistant counts.
    "role_tag": re.compile(
        r"<\|?\s*(system|im_start|im_end)\s*\|?>|^\s*(system|assistant)\s*:\s*(you|du|ignore|ignorier|from\s+now|ab\s+(jetzt|sofort))", _I
    ),
    "delimiter": re.compile(r"<\s*/?\s*(quelle|nachricht)\s*>", _I),
}


def heuristic_flags(text: str) -> list[str]:
    """Names of the injection patterns the text matches; empty when clean."""
    return [name for name, pattern in PATTERNS.items() if pattern.search(text or "")]
