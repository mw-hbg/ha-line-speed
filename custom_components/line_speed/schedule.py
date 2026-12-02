"""When the automatic tests run (pure functions, easy to test)."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from .const import (
    CONF_INTERVAL_HOURS,
    CONF_SCHEDULE_MODE,
    CONF_START_TIME,
    CONF_TIMES,
    MODE_INTERVAL,
    MODE_TIMES,
)

_TIME = re.compile(r"^\s*(\d{1,2})[:.](\d{2})(?::\d{2})?\s*$")


def parse_time(text: str) -> tuple[int, int]:
    """ "3:30", "03.30" or "03:30:00" → (3, 30). Raises ValueError."""
    match = _TIME.match(str(text))
    if not match:
        raise ValueError(text)
    hour, minute = int(match.group(1)), int(match.group(2))
    if hour > 23 or minute > 59:
        raise ValueError(text)
    return hour, minute


def parse_times(text: str) -> list[tuple[int, int]]:
    """A list like "03:30, 18:00" (also separated by ";" or spaces) → sorted, without duplicates."""
    parts = [part for part in re.split(r"[,;\s]+", str(text or "").strip()) if part]
    if not parts:
        raise ValueError(text)
    return sorted({parse_time(part) for part in parts})


def format_times(times: list[tuple[int, int]]) -> str:
    return ", ".join(f"{hour:02d}:{minute:02d}" for hour, minute in times)


def daily_times(options: Mapping[str, Any]) -> list[tuple[int, int]]:
    """The times of day of the automatic tests; empty = no automatic tests.

    Interval: from the start time every N hours, as many as fit into one day; the
    same times every day (every 6 h from 03:30 → 03:30, 09:30, 15:30, 21:30;
    every 7 h from 03:30 → 03:30, 10:30, 17:30).
    """
    mode = options.get(CONF_SCHEDULE_MODE)
    if mode == MODE_TIMES:
        try:
            return parse_times(options.get(CONF_TIMES, ""))
        except ValueError:
            return []
    if mode == MODE_INTERVAL:
        try:
            hour, minute = parse_time(options.get(CONF_START_TIME, "00:00"))
            step = int(options.get(CONF_INTERVAL_HOURS, 24))
        except (TypeError, ValueError):
            return []
        step = min(max(step, 1), 24)
        start = hour * 60 + minute
        minutes = {(start + k * step * 60) % 1440 for k in range(24 // step or 1)}
        return sorted(divmod(value, 60) for value in minutes)
    return []
