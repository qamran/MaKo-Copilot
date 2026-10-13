"""Shared types for the domain tools."""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ToolRecord:
    """What a tool card shows: the call's input, its structured output, and whether it succeeded."""

    tool: str
    input: dict
    output: Any
    ok: bool = True
