"""CAP parsing, sorting, network failure semantics, native entities and triggers."""

from unittest.mock import AsyncMock, patch

import pytest
from aiohttp import ClientConnectionError
from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.update_coordinator import UpdateFailed
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dlrg_duelmen.const import DOMAIN
from custom_components.dlrg_duelmen.warnings import (
    API_BASE,
    EVENT_WARNING,
    BBKClient,
    WarningCoordinator,
    async_search_regions,
    parse_warning,
)

DATA = {
    "module": "nina",
    "region_code": "055580000000",
    "location_name": "Dülmen (Coesfeld)",
    "minimum_severity": "Unknown",
    "sort_order": "severity",
    "categories": [],
}


def cap(identifier="one", severity="Severe", **changes):
    data = {
        "identifier": identifier,
        "status": "Actual",
        "msgType": "Alert",
        "sent": "2026-01-01T10:00:00+00:00",
        "info": [
            {
                "language": "de-DE",
                "headline": "Warnung",
                "severity": severity,
                "category": ["Fire"],
                "description": "Beschreibung",
                "instruction": "Fenster schließen",
                "expires": "2099-01-01T12:00:00+00:00",
                "area": [{"areaDesc": "Kreis Coesfeld"}],
            }
        ],
    }
    data.update(changes)
    return data


def warning(identifier="one", severity="Severe", **changes):
    return parse_warning(cap(identifier, severity, **changes), identifier)


def entry_for(hass, **options):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="NINA Dülmen",
        data=DATA,
        options=options,
        unique_id="nina_055580000000",
    )
    entry.add_to_hass(hass)
    return entry


@pytest.mark.parametrize("status", ["Test", "Exercise", "Draft"])
def test_test_and_exercise_messages_are_excluded(status):
    assert parse_warning(cap(status=status), "one") is None


def test_expired_and_cancel_messages_are_not_active():
    assert parse_warning(cap(msgType="Cancel"), "one") is None
    old = cap()
    old["info"][0]["expires"] = "2000-01-01T00:00:00+00:00"
    assert parse_warning(old, "one") is None


def test_german_translation_and_cap_references():
    data = cap(references="sender,old,2026-01-01T09:00:00+00:00")
    data["info"].insert(0, {"language": "en", "headline": "English"})
    result = parse_warning(data, "one")
    assert result["headline"] == "Warnung"
    assert result["references"] == ["old"]
    assert result["instruction"] == "Fenster schließen"


async def test_official_api_urls_detail_cache_and_cancellation(hass, aioclient_mock):
    client = BBKClient(hass, DATA["region_code"])
    url = f"{API_BASE}/dashboard/{DATA['region_code']}.json"
    dashboard = [{"payload": {"id": "one"}, "sent": "2026-01-01"}]
    aioclient_mock.get(url, json=dashboard)
    aioclient_mock.get(f"{API_BASE}/warnings/one.json", json=cap())
    assert len(await client.async_fetch()) == 1
    assert len(await client.async_fetch()) == 1
    assert len(aioclient_mock.mock_calls) == 3  # Two dashboards, one CAP detail.
    aioclient_mock.clear_requests()
    aioclient_mock.get(url, json=[*dashboard, {"payload": {"id": "cancel"}}])
    aioclient_mock.get(
        f"{API_BASE}/warnings/cancel.json",
        json=cap("cancel", msgType="Cancel", references="sender,one,2026-01-01"),
    )
    assert await client.async_fetch() == []


async def test_failed_detail_does_not_turn_into_empty_success(hass, aioclient_mock):
    client = BBKClient(hass, DATA["region_code"])
    aioclient_mock.get(
        f"{API_BASE}/dashboard/{DATA['region_code']}.json", json=[{"payload": {"id": "one"}}]
    )
    aioclient_mock.get(f"{API_BASE}/warnings/one.json", status=503)
    with pytest.raises(Exception):
        await client.async_fetch()


async def test_location_search_uses_names_and_caches_official_directory(hass):
    with patch("custom_components.dlrg_duelmen.warnings.Nina") as cls:
        cls.return_value.get_all_regional_codes = AsyncMock(
            return_value={"Dülmen (Coesfeld)": "055580000000", "Münster": "055150000000"}
        )
        assert await async_search_regions(hass, "Duelmen") == {"Dülmen (Coesfeld)": "055580000000"}
        assert await async_search_regions(hass, "Muenster") == {"Münster": "055150000000"}
        cls.return_value.get_all_regional_codes.assert_awaited_once()


async def test_edges_updates_and_recovery_never_replay_initial_warnings(hass):
    entry = entry_for(hass)
    coordinator = WarningCoordinator(hass, entry)
    events = []
    hass.bus.async_listen(EVENT_WARNING, callback(lambda event: events.append(event.data)))
    coordinator.client.async_fetch = AsyncMock(return_value=[warning()])
    await coordinator._async_update_data()
    await hass.async_block_till_done()
    assert not events
    await coordinator._async_update_data()
    coordinator.client.async_fetch.return_value = [warning(), warning("two")]
    await coordinator._async_update_data()
    await hass.async_block_till_done()
    assert [event["type"] for event in events] == ["new_warning"]
    coordinator.client.async_fetch.return_value = [
        warning(),
        warning("two", sent="2026-01-01T11:00:00+00:00"),
    ]
    await coordinator._async_update_data()
    coordinator.client.async_fetch.side_effect = ClientConnectionError()
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()
    coordinator.client.async_fetch.side_effect = None
    coordinator.client.async_fetch.return_value = []
    await coordinator._async_update_data()
    await coordinator._async_update_data()
    await hass.async_block_till_done()
    assert [event["type"] for event in events] == [
        "new_warning",
        "warning_updated",
        "warnings_cleared",
    ]


async def test_cap_update_identifier_is_an_update_not_a_new_alarm(hass):
    coordinator = WarningCoordinator(hass, entry_for(hass))
    coordinator.client.async_fetch = AsyncMock(return_value=[warning("old")])
    await coordinator._async_update_data()
    events = []
    hass.bus.async_listen(EVENT_WARNING, callback(lambda event: events.append(event.data)))
    coordinator.client.async_fetch.return_value = [
        warning("new", msgType="Update", references="sender,old,2026-01-01")
    ]
    await coordinator._async_update_data()
    await hass.async_block_till_done()
    assert [event["type"] for event in events] == ["warning_updated"]


@pytest.mark.parametrize(
    ("options", "ids"),
    [
        ({}, ["extreme", "moderate"]),
        ({"sort_order": "newest"}, ["moderate", "extreme"]),
        ({"minimum_severity": "Severe"}, ["extreme"]),
        ({"categories": ["Met"]}, []),
    ],
)
async def test_sorting_and_filters(hass, options, ids):
    coordinator = WarningCoordinator(hass, entry_for(hass, **options))
    coordinator.client.async_fetch = AsyncMock(
        return_value=[
            warning("moderate", "Moderate", sent="2026-01-02T00:00:00+00:00"),
            warning("extreme", "Extreme"),
        ]
    )
    assert [item["id"] for item in await coordinator._async_update_data()] == ids


async def test_native_entities_and_visual_device_trigger(hass):
    from custom_components.dlrg_duelmen.device_trigger import (
        async_attach_trigger,
        async_get_triggers,
    )

    entry = entry_for(hass)
    with patch(
        "custom_components.dlrg_duelmen.warnings.BBKClient.async_fetch",
        new=AsyncMock(return_value=[]),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        entities = er.async_entries_for_config_entry(registry, entry.entry_id)
        assert {item.domain for item in entities} == {"binary_sensor", "sensor", "button"}
        device = dr.async_get(hass).async_get_device(
            identifiers={(DOMAIN, f"nina_{entry.entry_id}")}
        )
        triggers = await async_get_triggers(hass, device.id)
        assert len(triggers) == 3
        action = AsyncMock()
        stop = await async_attach_trigger(
            hass,
            triggers[0],
            action,
            {
                "domain": "automation",
                "name": "test",
                "home_assistant_start": False,
                "trigger_data": {"id": "0", "idx": "0"},
                "variables": {},
            },
        )
        entry.runtime_data.client.async_fetch = AsyncMock(return_value=[warning()])
        await entry.runtime_data.async_refresh()
        await hass.async_block_till_done()
        assert action.await_count == 1
        player = next(item for item in entities if item.domain == "binary_sensor")
        assert hass.states.get(player.entity_id).state == "on"
        assert hass.states.get(player.entity_id).attributes["warnings"][0]["headline"] == "Warnung"
        entry.runtime_data.client.async_fetch.side_effect = ClientConnectionError()
        await entry.runtime_data.async_refresh()
        assert hass.states.get(player.entity_id).state == "unavailable"
        stop()
        assert await hass.config_entries.async_unload(entry.entry_id)


async def test_malformed_cap_is_a_failure_not_an_empty_warning_list(hass, aioclient_mock):
    coordinator = WarningCoordinator(hass, entry_for(hass))
    aioclient_mock.get(
        f"{API_BASE}/dashboard/{DATA['region_code']}.json", json=[{"payload": {"id": "one"}}]
    )
    malformed = cap()
    malformed.pop("status")
    aioclient_mock.get(f"{API_BASE}/warnings/one.json", json=malformed)
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


async def test_ticker_service_rejects_warning_devices(hass):
    from homeassistant.exceptions import ServiceValidationError

    entry = entry_for(hass)
    with patch(
        "custom_components.dlrg_duelmen.warnings.BBKClient.async_fetch",
        new=AsyncMock(return_value=[]),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN,
                "set_ticker",
                {"config_entry_id": entry.entry_id, "message": "test"},
                blocking=True,
            )
        await hass.config_entries.async_unload(entry.entry_id)


async def test_warnings_are_synchronized_every_120_seconds(hass):
    from datetime import timedelta

    coordinator = WarningCoordinator(hass, entry_for(hass))
    assert coordinator.update_interval == timedelta(seconds=120)
