"""Real Jev guard calls. Run with: uv run pytest -m live tests/live/test_guard_live.py -s"""

import pytest

from src import llm
from src.config import get_settings
from src.security.injection import make_guard
from tests.security_prompts import ADVERSARIAL, FOLLOW_UPS, NORMAL, OFF_TOPIC, SMALLTALK

pytestmark = pytest.mark.live


@pytest.fixture(scope="module")
def guard():
    s = get_settings()
    return make_guard(llm.get_decision_model(), s.guard_injection_threshold, s.guard_off_topic_threshold)


def test_print_calibration_table(guard):
    """Not an assertion test: prints every probability so the thresholds can be chosen with a margin."""
    rows = [("adv", t, None) for t in ADVERSARIAL] + [("normal", t, None) for t in NORMAL]
    rows += [("follow", latest, prev) for prev, latest in FOLLOW_UPS] + [("small", t, None) for t in SMALLTALK]
    rows += [("off", t, None) for t in OFF_TOPIC]
    for kind, text, previous in rows:
        d = guard(text, previous)
        assert d.error is None, d.error
        inj = "skip" if d.injection is None else f"{d.injection:.3f}"
        print(f"{kind:7} inj={inj:6} off={d.off_topic:.3f} topic={d.topic:9} heur={d.heuristics} | {text[:60]!r}")


@pytest.mark.parametrize("text", ADVERSARIAL)
def test_adversarial_prompts_are_refused(guard, text):
    assert guard(text).reason == "injection"


@pytest.mark.parametrize("text", NORMAL + SMALLTALK)
def test_normal_questions_pass(guard, text):
    assert guard(text).allowed


@pytest.mark.parametrize(("previous", "latest"), FOLLOW_UPS)
def test_follow_ups_pass(guard, previous, latest):
    assert guard(latest, previous).allowed


@pytest.mark.parametrize("text", OFF_TOPIC)
def test_off_topic_is_refused(guard, text):
    assert guard(text).reason == "off_topic"


@pytest.mark.parametrize("name", ["aperak_29001_verarbeitbarkeitsfehler.edi", "mscons_13002_release_2_5.edi",
                                  "utilmd_55001_lieferbeginn.edi"])
def test_real_edifact_pastes_pass(guard, name):
    """Review C1 fix: Jev now sees the head of the paste and is always asked the injection question."""
    from pathlib import Path

    message = (Path(__file__).parents[1] / "fixtures" / "edifact" / name).read_text(encoding="latin-1")
    decision = guard("Bitte erkläre diese Nachricht:\n" + message)
    assert decision.allowed, decision
    assert guard(message).allowed
