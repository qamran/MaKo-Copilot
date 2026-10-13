from datetime import date

import pytest

from src.tools.common import ToolRecord
from src.tools.deadlines import RULES, calc_deadline, compute


@pytest.mark.parametrize(
    ("key", "anchor", "latest"),
    [
        # Test cases from docs/research/2026-10-13-deadline-verification.md and the Phase 0 research
        ("wim.anmeldung", date(2026, 12, 1), "2026-11-09"),
        ("wim.anmeldung.erstmalig", date(2026, 12, 1), "2026-11-20"),
        ("wim.abmeldung", date(2026, 12, 1), "2026-11-02"),
        ("gpke.anmeldung", date(2027, 1, 1), "2026-12-29"),
        ("gpke.anmeldung", date(2026, 10, 19), "2026-10-15"),
        ("gpke.anmeldung", date(2026, 10, 20), "2026-10-18"),
        ("gpke.anmeldung", date(2026, 12, 28), "2026-12-22"),
        ("wim.anmeldung.antwort", date(2026, 12, 23), "2027-01-05"),
        ("gpke.lieferbeginn.antwort_nb", date(2026, 11, 17), "2026-11-19T11:00"),
    ],
)
def test_verified_cases(key, anchor, latest):
    assert compute(key, anchor).latest == latest


def test_korridor_gives_both_ends():
    d = compute("wim.korridor", date(2027, 1, 1))
    assert (d.earliest, d.latest) == ("2026-12-16", "2027-01-15")


def test_window_before():
    d = compute("wim.verpflichtungsanfrage", date(2026, 12, 1))
    assert d.earliest < d.latest


def test_result_explains_skipped_days_and_cites_the_source():
    d = compute("wim.anmeldung", date(2026, 12, 1))
    assert any("Buß- und Bettag" in s for s in d.skipped)
    assert "WiM Teil 1" in d.source and "09.11.2026" in d.text


def test_every_rule_has_a_source_and_computes():
    assert len(RULES) == 23
    for key, rule in RULES.items():
        assert rule.source and rule.label
        compute(key, date(2026, 11, 2))


def test_tool_returns_record_and_refuses_unverified_years():
    ok = calc_deadline.invoke({"name": "calc_deadline", "args": {"rule": "wim.anmeldung", "anchor_date": "2026-12-01"}, "id": "1", "type": "tool_call"})
    assert isinstance(ok.artifact, ToolRecord) and ok.artifact.output["latest"] == "2026-11-09"
    old = calc_deadline.invoke({"name": "calc_deadline", "args": {"rule": "wim.anmeldung", "anchor_date": "2019-12-01"}, "id": "2", "type": "tool_call"})
    assert not old.artifact.ok and "2025" in old.content
