"""State of one Line Speed entry: last values, running test, schedule."""

from __future__ import annotations

import logging
import threading
from datetime import datetime
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DURATION,
    CONF_SERVER,
    CONF_SERVER_ID,
    DEFAULT_OPTIONS,
    DOMAIN,
    MAX_DURATION,
    MIN_DURATION,
    SERVER_AUTO,
    STORAGE_VERSION,
    TEST_ALL,
    TEST_DOWNLOAD,
    TEST_PING,
    TEST_UPLOAD,
    TESTS,
)
from .schedule import daily_times
from .speedtest import Server, SpeedtestError, run_test_blocking

_LOGGER = logging.getLogger(__name__)

VALUES = ("ping", "jitter", "download", "upload")


class LineSpeedRuntime:
    """Everything the entities show; one per config entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}")
        self.values: dict[str, float | None] = dict.fromkeys(VALUES)
        self.servers: dict[str, dict[str, Any] | None] = dict.fromkeys(VALUES)
        self.last_test: datetime | None = None
        self.started: datetime | None = None
        self.running = False
        self.test: str | None = None
        self.phase: str | None = None
        self.last_error: dict[str, Any] | None = None
        self.schedule_active = True
        self.version = ""
        self._listeners: list[CALLBACK_TYPE] = []
        self._unsub_schedule: list[CALLBACK_TYPE] = []
        self._stop = threading.Event()

    # ---- options -------------------------------------------------------------

    @property
    def options(self) -> dict[str, Any]:
        return {**DEFAULT_OPTIONS, **self.entry.options}

    @property
    def fixed_server(self) -> Server | None:
        options = self.options
        if options.get(CONF_SERVER_ID, SERVER_AUTO) == SERVER_AUTO or not options.get(CONF_SERVER):
            return None
        try:
            return Server.from_dict(options[CONF_SERVER])
        except (KeyError, TypeError, ValueError):
            return None

    @property
    def duration(self) -> int:
        try:
            value = int(self.options.get(CONF_DURATION, DEFAULT_OPTIONS[CONF_DURATION]))
        except (TypeError, ValueError):
            value = DEFAULT_OPTIONS[CONF_DURATION]
        return min(max(value, MIN_DURATION), MAX_DURATION)

    # ---- storage -------------------------------------------------------------

    async def async_load(self) -> None:
        data = await self._store.async_load() or {}
        for key in VALUES:
            value = (data.get("values") or {}).get(key)
            self.values[key] = float(value) if isinstance(value, int | float) else None
            server = (data.get("servers") or {}).get(key)
            self.servers[key] = server if isinstance(server, dict) else None
        self.last_test = _parse(data.get("last_test"))
        self.started = _parse(data.get("started"))
        error = data.get("last_error")
        self.last_error = error if isinstance(error, dict) else None
        self.schedule_active = bool(data.get("schedule_active", True))

    @callback
    def _save(self) -> None:
        self._store.async_delay_save(self._data, 1)

    def _data(self) -> dict[str, Any]:
        return {
            "values": self.values,
            "servers": self.servers,
            "last_test": self.last_test.isoformat() if self.last_test else None,
            "started": self.started.isoformat() if self.started else None,
            "last_error": self.last_error,
            "schedule_active": self.schedule_active,
        }

    # ---- listeners -----------------------------------------------------------

    @callback
    def add_listener(self, listener: CALLBACK_TYPE) -> CALLBACK_TYPE:
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove

    @callback
    def _notify(self) -> None:
        for listener in list(self._listeners):
            listener()

    # ---- schedule ------------------------------------------------------------

    @callback
    def start_schedule(self) -> None:
        self.stop_schedule()
        for hour, minute in daily_times(self.options):
            self._unsub_schedule.append(
                async_track_time_change(self.hass, self._scheduled, hour=hour, minute=minute, second=0)
            )

    @callback
    def stop_schedule(self) -> None:
        while self._unsub_schedule:
            self._unsub_schedule.pop()()

    @callback
    def _scheduled(self, _now: datetime) -> None:
        if not self.schedule_active:
            _LOGGER.debug("Scheduled test skipped: schedule paused")
            return
        self.start_test(TEST_ALL)

    @callback
    def set_schedule_active(self, active: bool) -> None:
        self.schedule_active = active
        self._save()
        self._notify()

    # ---- tests ---------------------------------------------------------------

    @callback
    def start_test(self, test: str) -> bool:
        """Start a test in the background. False when one is already running."""
        if test not in TESTS:
            raise ValueError(test)
        if self.running:
            _LOGGER.info("Test '%s' not started: a test is already running", test)
            return False
        self.running = True
        self.test = test
        self.phase = None
        self.started = dt_util.utcnow()
        self._stop.clear()
        self._notify()
        self.entry.async_create_background_task(self.hass, self._run(test), f"{DOMAIN} test {test}")
        return True

    @callback
    def _set_phase(self, phase: str) -> None:
        if self.running and phase != self.phase:
            self.phase = phase
            self._notify()

    def _phase_from_thread(self, phase: str) -> None:
        self.hass.loop.call_soon_threadsafe(self._set_phase, phase)

    async def _run(self, test: str) -> None:
        try:
            result = await self.hass.async_add_executor_job(
                run_test_blocking, test, self.fixed_server, self.duration, self._phase_from_thread, self._stop
            )
        except SpeedtestError as err:
            self._error(test, err.reason, str(err))
        except Exception as err:  # noqa: BLE001 – never leave "running" on
            _LOGGER.exception("Unexpected error in test '%s'", test)
            self._error(test, "unknown", repr(err))
        else:
            server = result.server.as_dict()
            measured = {
                TEST_PING: ("ping", "jitter"),
                TEST_DOWNLOAD: ("download",),
                TEST_UPLOAD: ("upload",),
            }
            for kind, keys in measured.items():
                if test not in (TEST_ALL, kind):
                    continue
                for key in keys:
                    value = getattr(result, key)
                    if value is not None:
                        self.values[key] = round(value, 2)
                        self.servers[key] = server
            self.last_test = dt_util.utcnow()
            _LOGGER.debug("Test '%s' done: %s", test, self.values)
        finally:
            self.running = False
            self.test = None
            self.phase = None
            self._save()
            self._notify()

    def _error(self, test: str, reason: str, message: str) -> None:
        if reason == "stopped":
            return
        _LOGGER.warning("Test '%s' failed: %s", test, message)
        self.last_error = {
            "time": dt_util.utcnow().isoformat(),
            "test": test,
            "phase": self.phase,
            "reason": reason,
            "message": message[:250],
        }

    async def async_shutdown(self) -> None:
        """Unload: stop the schedule and a running test (it ends within a fraction of a second)."""
        self.stop_schedule()
        self._stop.set()
        await self._store.async_save(self._data())


def _parse(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    return dt_util.parse_datetime(value)
