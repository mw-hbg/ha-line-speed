"""Sensors: ping, jitter, download, upload, last test, test started."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfDataRate, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LineSpeedConfigEntry
from .entity import LineSpeedEntity
from .speedtest import Server


@dataclass(frozen=True, kw_only=True)
class ValueDescription(SensorEntityDescription):
    state_class: SensorStateClass = SensorStateClass.MEASUREMENT


VALUE_SENSORS = (
    ValueDescription(
        key="ping",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        suggested_display_precision=1,
    ),
    ValueDescription(
        key="download",
        device_class=SensorDeviceClass.DATA_RATE,
        native_unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
        suggested_display_precision=1,
    ),
    ValueDescription(
        key="upload",
        device_class=SensorDeviceClass.DATA_RATE,
        native_unit_of_measurement=UnitOfDataRate.MEGABITS_PER_SECOND,
        suggested_display_precision=1,
    ),
    ValueDescription(
        key="jitter",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.MILLISECONDS,
        suggested_display_precision=1,
        entity_registry_enabled_default=False,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LineSpeedConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    runtime = entry.runtime_data
    entities: list[SensorEntity] = [ValueSensor(runtime, description) for description in VALUE_SENSORS]
    entities += [TimeSensor(runtime, "last_test"), TimeSensor(runtime, "test_started")]
    async_add_entities(entities)


class ValueSensor(LineSpeedEntity, SensorEntity):
    """A measured value; keeps the last value when a test fails."""

    entity_description: ValueDescription

    def __init__(self, runtime, description: ValueDescription) -> None:
        super().__init__(runtime, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | None:
        return self.runtime.values.get(self.entity_description.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        server = self.runtime.servers.get(self.entity_description.key)
        if not server:
            return None
        try:
            return Server.from_dict(server).attributes()
        except (KeyError, TypeError, ValueError):
            return None


class TimeSensor(LineSpeedEntity, SensorEntity):
    """Time of the last successful test, or start of the running/last test."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        if self.translation_key == "last_test":
            return self.runtime.last_test
        return self.runtime.started
