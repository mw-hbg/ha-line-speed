"""Binary sensor: a test is running (with phase and last error)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LineSpeedConfigEntry
from .entity import LineSpeedEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: LineSpeedConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([RunningSensor(entry.runtime_data, "running")])


class RunningSensor(LineSpeedEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.RUNNING
    # The message of the last error can be long; it is not worth a recorder row.
    _unrecorded_attributes = frozenset({"last_error_message"})

    @property
    def is_on(self) -> bool:
        return self.runtime.running

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        error = self.runtime.last_error or {}
        return {
            "test": self.runtime.test,
            "phase": self.runtime.phase,
            "last_error_time": error.get("time"),
            "last_error_test": error.get("test"),
            "last_error": error.get("reason"),
            "last_error_message": error.get("message"),
        }
