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
