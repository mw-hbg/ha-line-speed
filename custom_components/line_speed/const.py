"""Constants for Line Speed."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "line_speed"
NAME: Final = "Line Speed"

# Tests
TEST_ALL: Final = "all"
TEST_PING: Final = "ping"
TEST_DOWNLOAD: Final = "download"
TEST_UPLOAD: Final = "upload"
TESTS: Final = (TEST_ALL, TEST_PING, TEST_DOWNLOAD, TEST_UPLOAD)

# Phases while a test runs (attribute "phase" of "Test running")
PHASE_SERVER: Final = "server"
PHASE_PING: Final = "ping"
PHASE_DOWNLOAD: Final = "download"
PHASE_UPLOAD: Final = "upload"

# Options
CONF_SCHEDULE_MODE: Final = "schedule_mode"
CONF_INTERVAL_HOURS: Final = "interval_hours"
CONF_START_TIME: Final = "start_time"
CONF_TIMES: Final = "times"
CONF_SERVER: Final = "server"
CONF_SERVER_ID: Final = "server_id"
CONF_DURATION: Final = "duration"

MODE_OFF: Final = "off"
MODE_INTERVAL: Final = "interval"
MODE_TIMES: Final = "times"
MODES: Final = (MODE_OFF, MODE_INTERVAL, MODE_TIMES)

SERVER_AUTO: Final = "auto"

DEFAULT_OPTIONS: Final = {
    CONF_SCHEDULE_MODE: MODE_TIMES,
    CONF_INTERVAL_HOURS: 6,
    CONF_START_TIME: "03:30:00",
    CONF_TIMES: "03:30",
    CONF_SERVER_ID: SERVER_AUTO,
    CONF_SERVER: None,
    CONF_DURATION: 10,
}

MIN_DURATION: Final = 5
MAX_DURATION: Final = 30

# Storage of the last values (survive a restart)
STORAGE_VERSION: Final = 1
