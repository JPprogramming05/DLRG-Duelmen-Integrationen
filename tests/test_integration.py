"""Verify actual HA platforms, availability, cleanup and diagnostics."""

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntryState
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry
from samsung_mdc.exceptions import MDCTimeoutError, MDCTLSAuthFailed, NAKError

from custom_components.samsungtv_mdc.const import DOMAIN
from custom_components.samsungtv_mdc.coordinator import (
    SamsungMDCDataUpdateCoordinator,
    SamsungMDCDevice,
)
from custom_components.samsungtv_mdc.diagnostics import async_get_config_entry_diagnostics

BASE = {"host": "192.168.1.50", "display_id": 1, "port": 1515, "scan_interval": 30, "pin": "0123"}


def fake_device():
    device = MagicMock(spec=SamsungMDCDevice)
    device.display_id = 1
    device.unsupported = set()
    device.async_status = AsyncMock(return_value=(1, 20, 0, 33))
    device.async_close = AsyncMock()
    for key in (
        "manual_lamp",
        "color_temperature",
        "ticker",
        "device_name",
        "serial_number",
        "model_name",
        "software_version",
    ):
        setattr(device, f"async_{key}", AsyncMock(side_effect=NAKError(1)))
    return device


def entry_for(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=BASE, unique_id="192.168.1.50-1")
    entry.add_to_hass(hass)
    return entry


async def test_platforms_load_and_unload(hass):
    entry = entry_for(hass)
    device = fake_device()
    with patch("custom_components.samsungtv_mdc.SamsungMDCDevice", return_value=device):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert entry.state is ConfigEntryState.LOADED
        entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        assert {item.domain for item in entities} == {
            "media_player",
            "sensor",
            "button",
            "number",
            "text",
            "binary_sensor",
        }
        assert (
            hass.states.get(
                next(item.entity_id for item in entities if item.domain == "media_player")
            ).state
            == "on"
        )
        assert all(item.disabled for item in entities if item.domain in ("number", "text"))
        assert await hass.config_entries.async_unload(entry.entry_id)
        device.async_close.assert_awaited_once()
        assert not hass.services.has_service(DOMAIN, "set_ticker")


async def test_disconnected_display_is_unavailable_and_recovers(hass):
    entry = entry_for(hass)
    device = fake_device()
    with patch("custom_components.samsungtv_mdc.SamsungMDCDevice", return_value=device):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coordinator = entry.runtime_data.coordinator
        registry = er.async_get(hass)
        player = next(
            item.entity_id
            for item in er.async_entries_for_config_entry(registry, entry.entry_id)
            if item.domain == "media_player"
        )
        device.async_status.side_effect = MDCTimeoutError("offline")
        await coordinator.async_refresh()
        assert not coordinator.last_update_success
        assert hass.states.get(player).state == "unavailable"
        device.async_status.side_effect = None
        await coordinator.async_refresh()
        assert coordinator.last_update_success
        assert hass.states.get(player).state == "on"
        await hass.config_entries.async_unload(entry.entry_id)


async def test_setup_failure_closes_socket(hass):
    entry = entry_for(hass)
    device = fake_device()
    device.async_status.side_effect = MDCTimeoutError("offline")
    with patch("custom_components.samsungtv_mdc.SamsungMDCDevice", return_value=device):
        assert not await hass.config_entries.async_setup(entry.entry_id)
        assert entry.state is ConfigEntryState.SETUP_RETRY
        device.async_close.assert_awaited_once()


async def test_unsupported_features_are_not_polled_repeatedly(hass):
    entry = entry_for(hass)
    device = fake_device()
    coordinator = SamsungMDCDataUpdateCoordinator(hass, entry, device)
    state = await coordinator._async_update_data()
    coordinator.async_set_updated_data(state)
    await coordinator._async_update_data()
    assert state.manual_lamp is None
    assert state.ticker == ()
    assert device.async_ticker.await_count == 1
    assert coordinator.update_interval == timedelta(seconds=30)


async def test_auth_failure_requests_reauth(hass):
    entry = entry_for(hass)
    device = fake_device()
    device.async_status.side_effect = MDCTLSAuthFailed(1)
    coordinator = SamsungMDCDataUpdateCoordinator(hass, entry, device)
    with pytest.raises(ConfigEntryAuthFailed):
        await coordinator._async_update_data()


async def test_optional_timeout_does_not_break_core_status(hass):
    entry = entry_for(hass)
    device = fake_device()
    device.async_manual_lamp.side_effect = MDCTimeoutError("optional timeout")
    coordinator = SamsungMDCDataUpdateCoordinator(hass, entry, device)
    state = await coordinator._async_update_data()
    assert state.power == 1
    assert "manual_lamp" not in device.unsupported
    device.async_color_temperature.assert_not_awaited()


async def test_no_stale_success_when_offline(hass):
    entry = entry_for(hass)
    device = fake_device()
    coordinator = SamsungMDCDataUpdateCoordinator(hass, entry, device)
    coordinator.async_set_updated_data(await coordinator._async_update_data())
    device.async_status.side_effect = MDCTimeoutError("offline")
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    assert not coordinator.last_status_success


async def test_diagnostics_redact_pin_and_address(hass):
    entry = entry_for(hass)
    entry.runtime_data = MagicMock()
    entry.runtime_data.coordinator.last_update_success = True
    entry.runtime_data.device.unsupported = {"ticker"}
    result = await async_get_config_entry_diagnostics(hass, entry)
    assert result["data"]["pin"] == "**REDACTED**"
    assert result["data"]["host"] == "**REDACTED**"


async def test_announcements_enable_without_a_display_or_mdc_connection(hass):
    from homeassistant.data_entry_flow import FlowResultType

    from custom_components.samsungtv_mdc.announcements import DATA_KEY

    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert menu["type"] == FlowResultType.MENU
    assert menu["menu_options"] == ["display", "announcements"]
    form = await hass.config_entries.flow.async_configure(
        menu["flow_id"], {"next_step_id": "announcements"}
    )
    assert form["step_id"] == "announcements"
    with patch("custom_components.samsungtv_mdc.SamsungMDCDevice") as mdc:
        result = await hass.config_entries.flow.async_configure(form["flow_id"], {})
        await hass.async_block_till_done()
        assert result["data"] == {"module": "announcements"}
        assert hass.data[DATA_KEY].enabled
        assert hass.services.has_service(DOMAIN, "announce")
        mdc.assert_not_called()
        assert await hass.config_entries.async_unload(result["result"].entry_id)
        assert not hass.data[DATA_KEY].enabled
