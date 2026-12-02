"""Switch: pause the automatic tests (manual tests always work)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LineSpeedConfigEntry
from .entity import LineSpeedEntity
from .schedule import daily_times


async def async_setup_entry(
    hass: HomeAssistant, entry: LineSpeedConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities([ScheduleSwitch(entry.runtime_data, "schedule_active")])


class ScheduleSwitch(LineSpeedEntity, SwitchEntity):
    _attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool:
        return self.runtime.schedule_active

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        times = daily_times(self.runtime.options)
        return {"times": [f"{hour:02d}:{minute:02d}" for hour, minute in times]}

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.runtime.set_schedule_active(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.runtime.set_schedule_active(False)
