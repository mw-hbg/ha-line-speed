"""Set-up, entities, buttons, schedule switch, errors, options."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.line_speed.const import DOMAIN
from custom_components.line_speed.speedtest import Result, Server, SpeedtestError

from .conftest import setup_integration

SERVER = Server(id="7", url="http://example.invalid:8080/speedtest/upload.php", name="Stuttgart", sponsor="Op")
RUN = "custom_components.line_speed.runtime.run_test_blocking"
SERVERS = "custom_components.line_speed.config_flow.list_servers_blocking"


def fake_run(test, server, duration, on_phase, stop):
    on_phase("ping")
    result = Result(server=server or SERVER)
    if test in ("all", "ping"):
        result.ping, result.jitter = 12.34, 1.5
    if test in ("all", "download"):
        result.download = 512.5
    if test in ("all", "upload"):
        result.upload = 48.25
    return result


async def press(hass: HomeAssistant, entity_id: str) -> None:
    await hass.services.async_call("button", "press", {"entity_id": entity_id}, blocking=True)
    await hass.async_block_till_done()


async def test_config_flow_creates_one_entry(hass: HomeAssistant):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"]["schedule_mode"] == "times"
    await hass.async_block_till_done()
    again = await hass.config_entries.flow.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert again["type"] is FlowResultType.ABORT


async def test_entities_created(hass: HomeAssistant, entity_registry: er.EntityRegistry):
    await setup_integration(hass)
    names = {
        "button.line_speed_test_complete",
        "button.line_speed_test_ping",
        "button.line_speed_test_download",
        "button.line_speed_test_upload",
        "sensor.line_speed_ping",
        "sensor.line_speed_download",
        "sensor.line_speed_upload",
        "sensor.line_speed_last_test",
        "sensor.line_speed_test_started",
        "binary_sensor.line_speed_test_running",
        "switch.line_speed_schedule_active",
    }
    for entity_id in names:
        assert hass.states.get(entity_id) is not None, entity_id
    jitter = entity_registry.async_get("sensor.line_speed_jitter")
    assert jitter is not None and jitter.disabled_by is not None
    assert hass.states.get("sensor.line_speed_ping").attributes["state_class"] == "measurement"
    assert hass.states.get("switch.line_speed_schedule_active").attributes["times"] == ["03:30"]


async def test_complete_test(hass: HomeAssistant):
    await setup_integration(hass)
    with patch(RUN, side_effect=fake_run):
        await press(hass, "button.line_speed_test_complete")
    assert hass.states.get("sensor.line_speed_ping").state == "12.34"
    assert hass.states.get("sensor.line_speed_download").state == "512.5"
    assert hass.states.get("sensor.line_speed_upload").state == "48.25"
    assert hass.states.get("sensor.line_speed_download").attributes["server_name"] == "Stuttgart"
    assert hass.states.get("sensor.line_speed_last_test").state not in ("unknown", "unavailable")
    assert hass.states.get("sensor.line_speed_test_started").state not in ("unknown", "unavailable")
    running = hass.states.get("binary_sensor.line_speed_test_running")
    assert running.state == "off"
    assert running.attributes["phase"] is None


async def test_single_test_keeps_other_values(hass: HomeAssistant):
    await setup_integration(hass)
    with patch(RUN, side_effect=fake_run):
        await press(hass, "button.line_speed_test_ping")
    assert hass.states.get("sensor.line_speed_ping").state == "12.34"
    assert hass.states.get("sensor.line_speed_download").state == "unknown"


async def test_running_state(hass: HomeAssistant):
    await setup_integration(hass)
    seen = []

    @callback
    def record(event):
        state = event.data["new_state"]
        seen.append((state.state, state.attributes.get("test")))

    async_track_state_change_event(hass, "binary_sensor.line_speed_test_running", record)
    with patch(RUN, side_effect=fake_run):
        await press(hass, "button.line_speed_test_download")
    assert seen[0] == ("on", "download")
    assert seen[-1] == ("off", None)


async def test_second_start_ignored_while_running(hass: HomeAssistant):
    entry = await setup_integration(hass)
    entry.runtime_data.running = True
    with patch(RUN, side_effect=fake_run) as run:
        await press(hass, "button.line_speed_test_complete")
    run.assert_not_called()
    assert entry.runtime_data.start_test("all") is False


async def test_error_keeps_values(hass: HomeAssistant):
    await setup_integration(hass)
    with patch(RUN, side_effect=fake_run):
        await press(hass, "button.line_speed_test_complete")
    last = hass.states.get("sensor.line_speed_last_test").state
    with patch(RUN, side_effect=SpeedtestError("unreachable", "server down")):
        await press(hass, "button.line_speed_test_complete")
    assert hass.states.get("sensor.line_speed_download").state == "512.5"
    assert hass.states.get("sensor.line_speed_last_test").state == last
    running = hass.states.get("binary_sensor.line_speed_test_running")
    assert running.state == "off"
    assert running.attributes["last_error"] == "unreachable"
    assert running.attributes["last_error_test"] == "all"
    assert running.attributes["last_error_time"]


async def test_values_survive_reload(hass: HomeAssistant):
    entry = await setup_integration(hass)
    with patch(RUN, side_effect=fake_run):
        await press(hass, "button.line_speed_test_complete")
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": "switch.line_speed_schedule_active"}, blocking=True
    )
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.line_speed_upload").state == "48.25"
    assert hass.states.get("switch.line_speed_schedule_active").state == "off"


async def test_schedule_runs_and_pauses(hass: HomeAssistant):
    await setup_integration(hass, schedule_mode="times", times="04:00")
    calls = []

    def counting(*args):
        calls.append(args[0])
        return fake_run(*args)

    now = dt_util.now()
    at_four = now.replace(hour=4, minute=0, second=0, microsecond=0) + timedelta(days=1)
    with patch(RUN, side_effect=counting):
        async_fire_time_changed(hass, at_four)
        await hass.async_block_till_done()
        assert calls == ["all"]
        await hass.services.async_call(
            "switch", "turn_off", {"entity_id": "switch.line_speed_schedule_active"}, blocking=True
        )
        async_fire_time_changed(hass, at_four + timedelta(days=1))
        await hass.async_block_till_done()
        assert calls == ["all"]


async def test_options_flow(hass: HomeAssistant):
    entry = await setup_integration(hass)
    with patch(SERVERS, return_value=[SERVER]):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        assert result["type"] is FlowResultType.FORM
        bad = await hass.config_entries.options.async_configure(
            result["flow_id"],
            {
                "schedule_mode": "times",
                "times": "25:99",
                "interval_hours": 6,
                "start_time": "03:30:00",
                "server_id": "auto",
                "duration": 10,
            },
        )
        assert bad["errors"] == {"times": "invalid_times"}
        done = await hass.config_entries.options.async_configure(
            bad["flow_id"],
            {
                "schedule_mode": "interval",
                "times": "18:00,3:30",
                "interval_hours": 12,
                "start_time": "05:00:00",
                "server_id": "7",
                "duration": 15,
            },
        )
    assert done["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert entry.options["times"] == "03:30, 18:00"
    assert entry.options["server"]["name"] == "Stuttgart"
    assert hass.states.get("switch.line_speed_schedule_active").attributes["times"] == ["05:00", "17:00"]
    assert entry.runtime_data.fixed_server == SERVER
    assert entry.runtime_data.duration == 15


async def test_options_flow_without_server_list(hass: HomeAssistant):
    entry = await setup_integration(hass)
    with patch(SERVERS, side_effect=SpeedtestError("server_list", "offline")):
        result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["errors"] == {"base": "server_list"}
