"""Buttons: start a complete test or a single part."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import LineSpeedConfigEntry
from .const import TESTS
from .entity import LineSpeedEntity


async def async_setup_entry(
    hass: HomeAssistant, entry: LineSpeedConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback
) -> None:
    async_add_entities(TestButton(entry.runtime_data, test) for test in TESTS)


class TestButton(LineSpeedEntity, ButtonEntity):
    """Starts a test; ignored while another one runs."""

    def __init__(self, runtime, test: str) -> None:
        super().__init__(runtime, f"test_{test}")
        self._test = test

    async def async_press(self) -> None:
        self.runtime.start_test(self._test)
