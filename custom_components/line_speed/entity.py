"""Base class of all Line Speed entities."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, NAME
from .runtime import LineSpeedRuntime


class LineSpeedEntity(Entity):
    """One device "Line Speed" per entry; entities follow the runtime."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, runtime: LineSpeedRuntime, key: str) -> None:
        self.runtime = runtime
        self._attr_translation_key = key
        self._attr_unique_id = f"{runtime.entry.entry_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, runtime.entry.entry_id)},
            name=NAME,
            manufacturer="mw-hbg",
            model="Speed test (Speedtest.net servers)",
            sw_version=runtime.version,
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://github.com/mw-hbg/ha-line-speed",
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.runtime.add_listener(self.async_write_ha_state))
