"""Line Speed – internet speed tests (ping, download, upload) for Home Assistant."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.loader import async_get_integration

from .const import DOMAIN, STORAGE_VERSION
from .runtime import LineSpeedRuntime

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SENSOR, Platform.SWITCH]

type LineSpeedConfigEntry = ConfigEntry[LineSpeedRuntime]


async def async_setup_entry(hass: HomeAssistant, entry: LineSpeedConfigEntry) -> bool:
    runtime = LineSpeedRuntime(hass, entry)
    runtime.version = str((await async_get_integration(hass, DOMAIN)).version or "")
    await runtime.async_load()
    entry.runtime_data = runtime
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    runtime.start_schedule()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LineSpeedConfigEntry) -> bool:
    await entry.runtime_data.async_shutdown()
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Deleting the entry also deletes the stored last values."""
    await Store(hass, STORAGE_VERSION, f"{DOMAIN}.{entry.entry_id}").async_remove()
