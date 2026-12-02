"""Times of the automatic tests."""

from __future__ import annotations

import pytest

from custom_components.line_speed.schedule import daily_times, format_times, parse_time, parse_times


def test_parse():
    assert parse_time("3:30") == (3, 30)
    assert parse_time("03.30") == (3, 30)
    assert parse_time("03:30:00") == (3, 30)
    assert parse_times("18:00, 03:30;03:30 7:05") == [(3, 30), (7, 5), (18, 0)]
    assert format_times([(3, 30), (18, 0)]) == "03:30, 18:00"
    for bad in ("", "25:00", "12:60", "abc", "12"):
        with pytest.raises(ValueError):
            parse_times(bad)


def test_daily_times():
    assert daily_times({"schedule_mode": "off", "times": "03:30"}) == []
    assert daily_times({"schedule_mode": "times", "times": "18:00, 03:30"}) == [(3, 30), (18, 0)]
    assert daily_times({"schedule_mode": "times", "times": "nonsense"}) == []
    every6 = {"schedule_mode": "interval", "interval_hours": 6, "start_time": "03:30:00"}
    assert daily_times(every6) == [(3, 30), (9, 30), (15, 30), (21, 30)]
    every7 = {"schedule_mode": "interval", "interval_hours": 7, "start_time": "03:30"}
    assert daily_times(every7) == [(3, 30), (10, 30), (17, 30)]
    daily = {"schedule_mode": "interval", "interval_hours": 24, "start_time": "22:15"}
    assert daily_times(daily) == [(22, 15)]
    hourly = {"schedule_mode": "interval", "interval_hours": 1, "start_time": "00:05"}
    assert len(daily_times(hourly)) == 24
