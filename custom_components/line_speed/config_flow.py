"""Set-up (one click) and options (schedule, server, duration)."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlowWithReload
from homeassistant.core import callback
from homeassistant.helpers import selector

from .const import (
    CONF_DURATION,
    CONF_INTERVAL_HOURS,
    CONF_SCHEDULE_MODE,
    CONF_SERVER,
    CONF_SERVER_ID,
    CONF_START_TIME,
    CONF_TIMES,
    DEFAULT_OPTIONS,
    DOMAIN,
    MAX_DURATION,
    MIN_DURATION,
    MODE_TIMES,
    MODES,
    NAME,
    SERVER_AUTO,
)
from .schedule import format_times, parse_time, parse_times
from .speedtest import Server, SpeedtestError, list_servers_blocking

_LOGGER = logging.getLogger(__name__)


class LineSpeedConfigFlow(ConfigFlow, domain=DOMAIN):
    """One entry is enough: it measures the line of this Home Assistant."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()
        if user_input is not None:
            return self.async_create_entry(title=NAME, data={}, options=dict(DEFAULT_OPTIONS))
        return self.async_show_form(step_id="user")

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> LineSpeedOptionsFlow:
        return LineSpeedOptionsFlow()


class LineSpeedOptionsFlow(OptionsFlowWithReload):
    """Schedule, server and duration; saving reloads the entry (the schedule follows)."""

    def __init__(self) -> None:
        self._servers: dict[str, Server] | None = None

    async def _load_servers(self) -> bool:
        if self._servers is not None:
            return True
        try:
            servers = await self.hass.async_add_executor_job(list_servers_blocking, 10)
        except SpeedtestError as err:
            _LOGGER.warning("Server list for the options not available: %s", err)
            self._servers = {}
            return False
        self._servers = {server.id: server for server in servers}
        return True

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        current = {**DEFAULT_OPTIONS, **self.config_entry.options}
        errors: dict[str, str] = {}
        if not await self._load_servers():
            errors["base"] = "server_list"
        servers = dict(self._servers or {})
        saved = current.get(CONF_SERVER)
        if isinstance(saved, dict) and saved.get("id") and str(saved["id"]) not in servers:
            try:
                servers[str(saved["id"])] = Server.from_dict(saved)
            except (KeyError, TypeError, ValueError):
                pass

        if user_input is not None:
            errors.pop("base", None)
            options = {**current, **user_input}
            options[CONF_INTERVAL_HOURS] = int(options[CONF_INTERVAL_HOURS])
            options[CONF_DURATION] = int(options[CONF_DURATION])
            try:
                parse_time(options[CONF_START_TIME])
            except ValueError:
                errors[CONF_START_TIME] = "invalid_time"
            try:
                options[CONF_TIMES] = format_times(parse_times(options[CONF_TIMES]))
            except ValueError:
                if options[CONF_SCHEDULE_MODE] == MODE_TIMES:
                    errors[CONF_TIMES] = "invalid_times"
            server_id = options.get(CONF_SERVER_ID, SERVER_AUTO)
            if server_id == SERVER_AUTO:
                options[CONF_SERVER] = None
            elif server_id in servers:
                options[CONF_SERVER] = servers[server_id].as_dict()
            else:
                errors[CONF_SERVER_ID] = "unknown_server"
            if not errors:
                return self.async_create_entry(data=options)
            current = options

        server_options = [selector.SelectOptionDict(value=SERVER_AUTO, label="Automatic")]
        server_options += [
            selector.SelectOptionDict(value=server.id, label=server.label)
            for server in sorted(servers.values(), key=lambda s: (s.distance is None, s.distance or 0))
        ]
        schema = vol.Schema(
            {
                vol.Required(CONF_SCHEDULE_MODE, default=current[CONF_SCHEDULE_MODE]): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=list(MODES), translation_key=CONF_SCHEDULE_MODE, mode=selector.SelectSelectorMode.LIST
                    )
                ),
                vol.Required(CONF_TIMES, default=current[CONF_TIMES]): selector.TextSelector(),
                vol.Required(CONF_INTERVAL_HOURS, default=current[CONF_INTERVAL_HOURS]): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=1, max=24, step=1, unit_of_measurement="h", mode=selector.NumberSelectorMode.BOX
                    )
                ),
                vol.Required(CONF_START_TIME, default=current[CONF_START_TIME]): selector.TimeSelector(),
                vol.Required(CONF_SERVER_ID, default=current.get(CONF_SERVER_ID) or SERVER_AUTO): (
                    selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=server_options,
                            translation_key=CONF_SERVER_ID,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        )
                    )
                ),
                vol.Required(CONF_DURATION, default=current[CONF_DURATION]): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=MIN_DURATION,
                        max=MAX_DURATION,
                        step=1,
                        unit_of_measurement="s",
                        mode=selector.NumberSelectorMode.SLIDER,
                    )
                ),
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
