"""Input validation for chat messages: emptiness, length, control characters, and a per-session rate limit."""

import re
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from src.tools.edifact import extract_edifact

MAX_CHARS = 4_000
MAX_EDIFACT_CHARS = 20_000
# C0/C1 controls except \t \n \r, plus zero-width and bidi-override characters that can hide text.
_INVISIBLE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\x9f​-‏‪-‮⁠-⁤﻿]")


MIN_SEGMENTS = 3
_SEGMENT_TAG = re.compile(r"[A-Z]{3}(?:[+:]|$)")


def edifact_part(text: str) -> str | None:
    """The pasted EDIFACT message, or None. Needs MIN_SEGMENTS segments that each start with a tag, so a bare
    'UNB+' in front of prose cannot claim the EDIFACT treatment (larger limit, body hidden from the guard)."""
    body = extract_edifact(text)
    if body is None:
        return None
    una = body.startswith("UNA") and len(body) >= 9
    terminator, release, content = (body[8], body[6], body[9:]) if una else ("'", "?", body)
    split = re.split(rf"(?<!{re.escape(release)}){re.escape(terminator)}", content)
    segments = [s.strip() for s in split if s.strip()]
    if len(segments) < MIN_SEGMENTS or not all(_SEGMENT_TAG.match(s) for s in segments):
        return None
    return body


def delimit_paste(text: str) -> str:
    """The question as the model sees it: a pasted EDIFACT message is third-party data, so it goes inside
    <nachricht> like the tool's rendering. explain_edifact still reads the raw paste from the turn context."""
    edifact = edifact_part(text)
    return text.replace(edifact, f"<nachricht>\n{edifact}\n</nachricht>") if edifact else text


@dataclass(frozen=True)
class CheckedInput:
    ok: bool
    text: str
    reason: str = ""  # "empty", or a sentence for the user
    is_edifact: bool = False


def check_input(raw: str) -> CheckedInput:
    text = _INVISIBLE.sub("", raw or "").strip()
    if not text:
        return CheckedInput(ok=False, text="", reason="empty")
    edifact = edifact_part(text)
    if edifact is not None:
        if len(text) > MAX_EDIFACT_CHARS:
            return CheckedInput(False, text, f"The message is too long: at most {MAX_EDIFACT_CHARS:,} characters for an EDIFACT paste.", True)
        if len(text) - len(edifact) > MAX_CHARS:
            return CheckedInput(False, text, f"The text around the EDIFACT message is too long: at most {MAX_CHARS:,} characters.", True)
        return CheckedInput(True, text, is_edifact=True)
    if len(text) > MAX_CHARS:
        return CheckedInput(False, text, f"The question is too long: at most {MAX_CHARS:,} characters ({MAX_EDIFACT_CHARS:,} for an EDIFACT paste).")
    return CheckedInput(True, text)


class RateLimiter:
    """Sliding window: at most max_calls accepted messages per window_s seconds."""

    def __init__(self, max_calls: int = 20, window_s: float = 300, clock: Callable[[], float] = time.monotonic):
        self.max_calls, self.window_s, self.clock = max_calls, window_s, clock
        self.calls: deque[float] = deque()

    def allow(self) -> float | None:
        """None when the message is allowed (and counted); otherwise the seconds to wait."""
        now = self.clock()
        while self.calls and now - self.calls[0] >= self.window_s:
            self.calls.popleft()
        if len(self.calls) >= self.max_calls:
            return self.window_s - (now - self.calls[0])
        self.calls.append(now)
        return None
