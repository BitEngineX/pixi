"""Score rules shared by the CLI and the TUI (the table in the README)."""

from __future__ import annotations

import math
from collections.abc import Mapping

QUADRANTS = ("Q1", "Q2", "Q3", "Q4")

NQ1_BASE = 600.0  # important and urgent
NQ2_BASE = 350.0  # important, not urgent
NQ4_BASE = -150.0  # neither


def effective_base(quadrant: str, pending: Mapping[str, int]) -> float:
    """Base score of a quadrant, given how many tasks are still open in each one."""
    if quadrant == "Q1":
        return NQ1_BASE
    if quadrant == "Q2":
        return NQ2_BASE / 2 if pending.get("Q1") else NQ2_BASE
    if quadrant == "Q3":
        return 0.0
    if quadrant == "Q4":
        busy = pending.get("Q1") or pending.get("Q2") or pending.get("Q3")
        return NQ4_BASE * 2 if busy else NQ4_BASE
    raise ValueError("Task is not in a quadrant")


def score(quadrant: str, value: float, pending: Mapping[str, int]) -> float:
    """Points earned for completing a task of size ``value``."""
    base = effective_base(quadrant, pending)
    if quadrant == "Q3":
        return 0.0
    if not math.isfinite(value) or value < 0:
        raise ValueError("Value must be a number of 0 or more")
    if quadrant == "Q1":
        if value == 0:
            raise ValueError("Value 0 is not allowed for Q1 (the score is 600 / value)")
        points = base / value
    else:
        points = base * value
    if not math.isfinite(points):
        raise ValueError("Value is out of range")
    return points
