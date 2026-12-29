"""Verify actual MDC GET discovery, dynamic entities and explicit writes."""

from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.helpers import entity_registry as er
from samsung_mdc import commands
from samsung_mdc.exceptions import MDCTimeoutError, NAKError
from test_integration import entry_for, fake_device

from custom_components.dlrg_duelmen.mdc_capabilities import (
    PROBE_COMMANDS,
    CapabilityScanner,
    parse_response,
)


def test_response_validation_and_units():
    assert parse_response("panel_on_time", (6,)) == 6
    assert parse_response("brightness", (0,)) == 0
    assert parse_response("input_source", (0x64,)) == commands.INPUT_SOURCE.INPUT_SOURCE_STATE.IWB
    assert parse_response("network_standby", (1,)).name == "ON"
    with pytest.raises(ValueError):
        parse_response("brightness", (255,))
    with pytest.raises(ValueError):
        parse_response("screen_size", (0,))
    with pytest.raises(ValueError):
        parse_response("input_source", (0,))
    data = parse_response("error_status", (0, 0, 2, 2, 37, 2))
    assert data["temperature"] == 37
    assert data["flags"]["input_signal"] == "invalid"
    assert data["flags"]["fan"] == "none"
    assert parse_response("error_status", (0, 0, 2, 0, 255, 0))["temperature"] is None


async def test_probe_classifies_rejection_timeout_and_invalid_separately():
    scanner = CapabilityScanner()

    async def read(command):
        if command == "brightness":
            return (255,)
        if command == "input_source":
            raise MDCTimeoutError("temporary")
        if command == "panel_on_time":
            return (12,)
        raise NAKError(1)

    mock = AsyncMock(side_effect=read)
    await scanner.scan(mock, limit=len(PROBE_COMMANDS))
    assert scanner.states["input_source"] == "timeout"
    assert scanner.states["brightness"] == "invalid"
    assert scanner.states["screen_size"] == "rejected"
    assert scanner.values == {"panel_on_time": 12}
    mock.reset_mock()
    await scanner.scan(mock, limit=len(PROBE_COMMANDS))
    assert {call.args[0] for call in mock.await_args_list} == {
        "input_source",
        "panel_on_time",
    }
    scanner.reset_failures()
    await scanner.scan(mock, limit=len(PROBE_COMMANDS))
    assert scanner.states["brightness"] == "invalid"


async def test_supported_entities_discovered_after_starting_off(hass):
    entry = entry_for(hass)
    device = fake_device()
    device.async_status.return_value = (0, 20, 0, 33)

    responses = {
        "input_source": (0x64,),
        "error_status": (0, 0, 2, 2, 38, 2),
        "panel_on_time": (12,),
        "screen_size": (55,),
        "brightness": (73,),
        "energy_saving": (1,),
        "auto_source_switch": (1,),
        "network_standby": (1,),
        "panel_lock": (0,),
        "launcher_url_address": ("https://example.invalid/",),
    }

    async def read(command):
        if command in responses:
            return responses[command]
        raise NAKError(1)

    device.async_query_capability = AsyncMock(side_effect=read)
    with patch("custom_components.dlrg_duelmen.SamsungMDCDevice", return_value=device):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        device.async_query_capability.assert_not_awaited()
        device.async_set_capability.assert_not_awaited()
        device.async_status.return_value = (1, 20, 0, 33)
        coordinator = entry.runtime_data.coordinator
        for _ in range(5):
            await coordinator.async_refresh()
            await hass.async_block_till_done()
        registry = er.async_get(hass)
        entities = er.async_entries_for_config_entry(registry, entry.entry_id)
        by_key = {item.unique_id.rsplit("-mdc-", 1)[-1]: item for item in entities}
        assert hass.states.get(by_key["temperature"].entity_id).state == "38"
        assert float(hass.states.get(by_key["panel_hours"].entity_id).state) == 2
        assert hass.states.get(by_key["brightness"].entity_id).state == "73"
        assert hass.states.get(by_key["input_source"].entity_id).state == "Interactive Whiteboard"
        assert by_key["panel_lock"].disabled
        assert by_key["launcher_url"].disabled
        assert "contrast" not in by_key
        assert "sound_mode" not in by_key
        assert "picture_mode" not in by_key
        assert len({item.unique_id for item in entities}) == len(entities)
        device.async_set_capability.assert_not_awaited()
        await hass.services.async_call(
            "number",
            "set_value",
            {"entity_id": by_key["brightness"].entity_id, "value": 55},
            blocking=True,
        )
        device.async_set_capability.assert_awaited_once_with("brightness", 55)
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_manual_rescan_does_not_send_writes(hass):
    entry = entry_for(hass)
    device = fake_device()
    with patch("custom_components.dlrg_duelmen.SamsungMDCDevice", return_value=device):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coordinator = entry.runtime_data.coordinator
        await coordinator.async_rescan_capabilities()
        device.async_set_capability.assert_not_awaited()
        assert "input_source" in coordinator.capability_status
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_legacy_timeout_does_not_starve_other_queries(hass):
    entry = entry_for(hass)
    device = fake_device()
    device.async_manual_lamp.side_effect = MDCTimeoutError("temporary")
    from custom_components.dlrg_duelmen.coordinator import SamsungMDCDataUpdateCoordinator

    coordinator = SamsungMDCDataUpdateCoordinator(hass, entry, device)
    coordinator.async_set_updated_data(await coordinator._async_update_data())
    await coordinator._async_update_data()
    device.async_color_temperature.assert_awaited_once()


async def test_get_discovery_and_explicit_set_call_shape():
    from custom_components.dlrg_duelmen.coordinator import SamsungMDCDevice

    device = SamsungMDCDevice("127.0.0.1", 1, 1515, None, 1)
    device._client = AsyncMock()
    device._client.brightness.return_value = (52,)
    assert await device.async_query_capability("brightness") == (52,)
    device._client.brightness.assert_awaited_once_with(1)
    await device.async_set_capability("brightness", 60)
    device._client.brightness.assert_awaited_with(1, [60])
    with pytest.raises(ValueError):
        await device.async_query_capability("reset")
    device._client.reset.assert_not_awaited()
