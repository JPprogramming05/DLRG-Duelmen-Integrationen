"""Alarm normalization, source failures, flows and full platform setup."""

from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dlrg_duelmen.alarm import (
    EVENT_ALARM,
    AlarmCoordinator,
    normalize_divera,
    normalize_groupalarm,
)
from custom_components.dlrg_duelmen.const import DOMAIN

GA_API = "custom_components.dlrg_duelmen.modules.groupalarm.api.GroupAlarmAPI"
DIVERA_API = "custom_components.dlrg_duelmen.modules.divera.divera_api.DiveraAPI"


def ga_entry(hass=None):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="GroupAlarm Test",
        version=1,
        minor_version=1,
        unique_id="groupalarm_1",
        data={"module": "groupalarm", "api_token": "secret", "hub_name": "Test"},
        options={"organizations": [42], "enable_appointments": False, "alarmed_scan_interval": 0},
    )
    if hass:
        entry.add_to_hass(hass)
    return entry


def divera_entry(hass=None):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="DIVERA Test",
        version=1,
        minor_version=1,
        unique_id="divera_11111",
        data={
            "module": "divera",
            "cluster_id": "11111",
            "cluster_name": "Testwache",
            "base_api_url": "https://app.divera247.com/",
            "update_interval_data": 60,
            "update_interval_alarm": 30,
            "user_cluster_relations": {"123456": {"accesskey": "secret", "username": "Test User"}},
        },
    )
    if hass:
        entry.add_to_hass(hass)
    return entry


def raw_divera():
    return {
        "success": True,
        "data": {
            "ucr": {"123456": {"cluster_id": 11111, "name": "Testwache"}},
            "user": {
                "firstname": "Test",
                "lastname": "User",
                "access": {
                    "messages": True,
                    "alarm": True,
                    "news": True,
                    "status": True,
                    "status_vehicle": True,
                    "management": True,
                },
            },
            "cluster": {
                "name": "Testwache",
                "shortname": "TW",
                "status": {"2": {"id": 2, "name": "Verfügbar", "color_hex": "39CF00"}},
                "vehicle": {},
                "consumer": {"123456": {"firstname": "Test", "lastname": "User"}},
            },
            "alarm": {
                "items": {
                    "77": {
                        "id": 77,
                        "number": 77,
                        "title": "Wasserrettung",
                        "text": "ÜBUNG – Testmeldung",
                        "address": "Testweg 1",
                        "lat": 51.0,
                        "lng": 7.0,
                        "closed": False,
                        "date": 1798192800,
                    }
                },
                "sorting": [77],
            },
            "events": {},
            "monitor": {},
            "ts": 1798192800,
        },
    }


class FakeCoordinator(SimpleNamespace):
    __hash__ = object.__hash__


def fake_coordinator(data, **kwargs):
    return FakeCoordinator(
        data=data,
        last_update_success=True,
        async_add_listener=MagicMock(return_value=MagicMock()),
        **kwargs,
    )


def test_divera_real_keyword_and_exact_cluster_dedup():
    entry = divera_entry()
    data = raw_divera()["data"]
    normalized = normalize_divera(
        entry, {"u1": fake_coordinator(data), "u2": fake_coordinator(data)}
    )
    assert len(normalized) == 1
    assert normalized[0]["keyword"] == "Wasserrettung"
    assert normalized[0]["message"] == "ÜBUNG – Testmeldung"
    assert normalized[0]["address"] == "Testweg 1"
    assert normalized[0]["id"] == "divera:11111:77"
    data["alarm"]["items"]["77"]["closed"] = True
    assert normalize_divera(entry, {"u": fake_coordinator(data)}) == []


def test_groupalarm_uses_summary_closure_over_cached_details():
    entry = ga_entry()
    summary = {"id": 99, "endDate": "2000-01-01T00:00:00Z"}
    detailed = {
        "id": 99,
        "event": {"name": "Wasserrettung"},
        "message": "Test",
        "optionalContent": {"address": "Testweg"},
    }
    coord = fake_coordinator(
        {"organizations": {42: {"alarms": [summary], "latest_alarm": detailed}}},
        org_info={42: {"name": "Testwache"}},
    )
    assert normalize_groupalarm(entry, coord) == []
    summary["endDate"] = None
    alarm = normalize_groupalarm(entry, coord)[0]
    assert alarm["keyword"] == "Wasserrettung" and alarm["address"] == "Testweg"


async def test_common_events_do_not_replay_startup_and_failure_keeps_alarm(hass):
    ga = ga_entry(hass)
    divera = divera_entry(hass)
    profile = MockConfigEntry(
        domain=DOMAIN,
        title="Alarmdisplay",
        data={"module": "alarmdisplay", "sources": [ga.entry_id, divera.entry_id]},
    )
    profile.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=profile.entry_id, identifiers={(DOMAIN, f"alarmdisplay_{profile.entry_id}")}
    )
    ga_coord = fake_coordinator(
        {"organizations": {42: {"alarms": [], "latest_alarm": None}}},
        org_info={42: {"name": "Testwache"}},
    )
    dv_coord = fake_coordinator(raw_divera()["data"])
    hass.data["dlrg_duelmen_groupalarm"] = {ga.entry_id: ga_coord}
    hass.data["dlrg_duelmen_divera"] = {"11111": {"coordinator": {"123456": dv_coord}}}
    coord = AlarmCoordinator(hass, profile)
    events = []
    hass.bus.async_listen(EVENT_ALARM, lambda event: events.append(event.data))
    coord.async_set_updated_data(await coord._async_update_data())
    await hass.async_block_till_done()
    assert not events and len(coord.data["incidents"]) == 1
    # The second source reports the same-looking incident: distinct source IDs stay distinct.
    ga_coord.data["organizations"][42] = {
        "alarms": [{"id": 99}],
        "latest_alarm": {"id": 99, "event": {"name": "Wasserrettung"}, "message": "Test"},
    }
    coord.async_set_updated_data(await coord._async_update_data())
    await hass.async_block_till_done()
    assert len(coord.data["incidents"]) == 2
    assert [e["type"] for e in events] == ["alarm_received"]
    assert events[0]["device_id"] == device.id
    events.clear()
    dv_coord.last_update_success = False
    ga_coord.data["organizations"][42]["alarms"] = []
    coord.async_set_updated_data(await coord._async_update_data())
    await hass.async_block_till_done()
    assert coord.data["status"] == "partial"
    assert len(coord.data["incidents"]) == 1 and coord.data["incidents"][0]["stale"]
    assert not events
    dv_coord.last_update_success = True
    dv_coord.data["alarm"]["items"] = {}
    coord.async_set_updated_data(await coord._async_update_data())
    await hass.async_block_till_done()
    assert [e["type"] for e in events] == ["alarms_cleared"]
    coord._stop()


async def test_profile_and_provider_flows(hass):
    from custom_components.dlrg_duelmen.modules.groupalarm.api import GroupAlarmAuthError

    with patch("custom_components.dlrg_duelmen.config_flow.async_setup_frontend", create=True):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert all(key in result["menu_options"] for key in ["groupalarm", "divera", "alarmdisplay"])
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"next_step_id": "alarmdisplay"}
    )
    assert result["reason"] == "no_alarm_sources"
    with (
        patch(
            GA_API + ".get_organizations",
            new=AsyncMock(return_value=[{"id": 42, "name": "Testwache"}]),
        ),
        patch(GA_API + ".get_user", new=AsyncMock(return_value={"id": 1})),
        patch("custom_components.dlrg_duelmen.async_setup_entry", new=AsyncMock(return_value=True)),
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "groupalarm"}
        )
        assert result["step_id"] == "groupalarm"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {"hub_name": "Testwache", "api_token": "secret", "enable_appointments": False},
        )
        assert result["step_id"] == "groupalarm_orgs"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"organizations": ["42"]}
        )
        assert result["data"]["module"] == "groupalarm"
        assert result["result"].unique_id == "groupalarm_1"
        ga_id = result["result"].entry_id
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "alarmdisplay"}
        )
        assert result["step_id"] == "alarmdisplay"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"name": "Eingang", "sources": [ga_id]}
        )
        assert result["data"]["sources"] == [ga_id]
        # Authentication failures remain readable in the nested provider flow.
        with patch(GA_API + ".get_organizations", new=AsyncMock(side_effect=GroupAlarmAuthError())):
            flow = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
            flow = await hass.config_entries.flow.async_configure(
                flow["flow_id"], {"next_step_id": "groupalarm"}
            )
            flow = await hass.config_entries.flow.async_configure(
                flow["flow_id"], {"hub_name": "X", "api_token": "bad"}
            )
            assert flow["errors"] == {"base": "invalid_auth"}


async def test_divera_api_key_flow_and_options(hass):
    from custom_components.dlrg_duelmen.modules.divera.divera_api import DiveraAPIClient

    with (
        patch.object(
            DiveraAPIClient, "_request_pull_all", new=AsyncMock(return_value=raw_divera())
        ),
        patch("custom_components.dlrg_duelmen.async_setup_entry", new=AsyncMock(return_value=True)),
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "divera"}
        )
        assert result["step_id"] == "divera"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "divera_accesskey"}
        )
        assert result["step_id"] == "divera_accesskey"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "accesskey": "secret",
                "update_interval_data": 60,
                "update_interval_alarm": 30,
                "base_api_url": "https://app.divera247.com/",
            },
        )
        assert result["type"] == "create_entry" and result["data"]["module"] == "divera"
        assert result["result"].unique_id == "divera_11111"
        options = await hass.config_entries.options.async_init(result["result"].entry_id)
        assert options["step_id"] == "divera_init"
        options = await hass.config_entries.options.async_configure(
            options["flow_id"], {"next_step_id": "divera_user_select"}
        )
        assert options["step_id"] == "divera_user_select"


async def test_both_providers_load_native_entities_and_unload(hass):
    from custom_components.dlrg_duelmen.modules.divera.divera_api import DiveraAPI

    ga = ga_entry(hass)
    dv = divera_entry()
    with (
        patch(
            GA_API + ".get_organizations",
            new=AsyncMock(return_value=[{"id": 42, "name": "Testwache"}]),
        ),
        patch(GA_API + ".get_user", new=AsyncMock(return_value={"id": 1})),
        patch(GA_API + ".get_alarms", new=AsyncMock(return_value=[])),
        patch.object(
            DiveraAPI,
            "_request",
            new=AsyncMock(side_effect=lambda *args, **kwargs: deepcopy(raw_divera())),
        ),
    ):
        assert await hass.config_entries.async_setup(ga.entry_id)
        dv.add_to_hass(hass)
        assert await hass.config_entries.async_setup(dv.entry_id)
        await hass.async_block_till_done()
        registry = er.async_get(hass)
        ga_entities = er.async_entries_for_config_entry(registry, ga.entry_id)
        dv_entities = er.async_entries_for_config_entry(registry, dv.entry_id)
        assert {e.domain for e in ga_entities} >= {"sensor", "binary_sensor", "button"}
        assert {e.domain for e in dv_entities} >= {
            "sensor",
            "event",
            "device_tracker",
            "calendar",
            "select",
        }
        assert any(e.unique_id == "divera_123456_last_alarm" for e in dv_entities)
        assert hass.services.has_service(DOMAIN, "groupalarm_send_alarm_feedback")
        assert hass.services.has_service(DOMAIN, "divera_post_alarm")
        assert hass.services.has_service(DOMAIN, "divera_post_user_status")
        profile = MockConfigEntry(
            domain=DOMAIN,
            title="Eingang",
            version=1,
            minor_version=1,
            data={"module": "alarmdisplay", "sources": [ga.entry_id, dv.entry_id]},
        )
        profile.add_to_hass(hass)
        assert await hass.config_entries.async_setup(profile.entry_id)
        await hass.async_block_till_done()
        states = [
            hass.states.get(e.entity_id)
            for e in er.async_entries_for_config_entry(registry, profile.entry_id)
        ]
        assert any(s and s.state == "Wasserrettung" for s in states)
        assert await hass.config_entries.async_unload(profile.entry_id)
        assert await hass.config_entries.async_unload(dv.entry_id)
        assert await hass.config_entries.async_unload(ga.entry_id)


async def test_first_alarm_and_details_update_have_stable_trigger_data(hass):
    from custom_components.dlrg_duelmen.device_trigger import (
        async_attach_trigger,
        async_get_triggers,
    )

    source = divera_entry(hass)
    profile = MockConfigEntry(
        domain=DOMAIN,
        title="Alarmdisplay",
        data={"module": "alarmdisplay", "sources": [source.entry_id]},
    )
    profile.add_to_hass(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=profile.entry_id, identifiers={(DOMAIN, f"alarmdisplay_{profile.entry_id}")}
    )
    raw = raw_divera()["data"]
    raw["alarm"]["items"] = {}
    coord_source = fake_coordinator(raw)
    hass.data["dlrg_duelmen_divera"] = {"11111": {"coordinator": {"123456": coord_source}}}
    coord = AlarmCoordinator(hass, profile)
    coord.async_set_updated_data(await coord._async_update_data())
    events = []
    hass.bus.async_listen(EVENT_ALARM, lambda event: events.append(event.data))
    alarms = raw_divera()["data"]["alarm"]["items"]
    coord_source.data["alarm"]["items"] = alarms
    coord.async_set_updated_data(await coord._async_update_data())
    await hass.async_block_till_done()
    assert {event["type"] for event in events} == {"alarm_received", "alarm_active"}
    assert events[0]["incident"]["keyword"] == "Wasserrettung"
    triggers = await async_get_triggers(hass, device.id)
    assert {t["type"] for t in triggers} == {
        "alarm_received",
        "alarm_active",
        "alarm_updated",
        "alarms_cleared",
    }
    action = AsyncMock()
    remove = await async_attach_trigger(
        hass,
        next(t for t in triggers if t["type"] == "alarm_updated"),
        action,
        {"name": "test", "trigger_data": {}, "variables": {}},
    )
    alarms["77"]["title"] = "Geändertes Stichwort"
    coord.async_set_updated_data(await coord._async_update_data())
    await hass.async_block_till_done()
    action.assert_awaited_once()
    assert events[-1]["type"] == "alarm_updated"
    remove()
    coord._stop()


async def test_diagnostics_do_not_export_alarm_texts_or_credentials(hass):
    from custom_components.dlrg_duelmen.diagnostics import async_get_config_entry_diagnostics

    for entry, runtime in [
        (ga_entry(), fake_coordinator({"api_token": "secret", "message": "private"})),
        (divera_entry(), {"u": fake_coordinator({"accesskey": "secret", "message": "private"})}),
    ]:
        entry.runtime_data = runtime
        result = await async_get_config_entry_diagnostics(hass, entry)
        assert "secret" not in str(result) and "private" not in str(result)


async def test_profile_binary_is_unknown_without_complete_sources(hass):
    from custom_components.dlrg_duelmen.alarm_entity import AlarmBinarySensor

    profile = MockConfigEntry(
        domain=DOMAIN, title="Test", data={"module": "alarmdisplay", "sources": ["gone"]}
    )
    profile.add_to_hass(hass)
    coord = AlarmCoordinator(hass, profile)
    coord.async_set_updated_data(await coord._async_update_data())
    entity = AlarmBinarySensor(coord)
    assert not entity.available
    assert coord.data["status"] == "unavailable" and not coord.data["incidents"]
    coord._stop()


@pytest.mark.parametrize("method,calls", [("GET", 2), ("POST", 1), ("PUT", 1), ("DELETE", 1)])
async def test_divera_never_retries_uncertain_writes(hass, method, calls):
    from homeassistant.exceptions import ConfigEntryNotReady

    from custom_components.dlrg_duelmen.modules.divera.divera_api import DiveraAPIClient

    api = DiveraAPIClient(hass, "https://app.divera247.com/", max_retries=1)
    with patch.object(api._session, "request", side_effect=TimeoutError) as request:
        with pytest.raises(ConfigEntryNotReady):
            await api._request("api/v2/test", method)
    assert request.call_count == calls


@pytest.mark.parametrize(
    "value,expected",
    [
        ("2026-12-25T10:00:00Z", 1798192800),
        (1798192800, 1798192800),
        ("1798192800", 1798192800),
        (None, 0),
        ("invalid", 0),
    ],
)
def test_shared_timestamp_ordering(value, expected):
    from custom_components.dlrg_duelmen.alarm import alarm_timestamp

    assert alarm_timestamp(value) == expected


def test_successful_divera_user_view_overrides_stale_view():
    entry = divera_entry()
    stale = fake_coordinator(raw_divera()["data"])
    stale.last_update_success = False
    current = fake_coordinator(raw_divera()["data"])
    current.data["alarm"]["items"]["77"]["title"] = "Aktuelles Stichwort"
    for users in [{"old": stale, "new": current}, {"new": current, "old": stale}]:
        incident = normalize_divera(entry, users)[0]
        assert incident["keyword"] == "Aktuelles Stichwort" and not incident["stale"]


async def test_divera_actions_resolve_renamed_entities_and_entity_targets(hass):
    from custom_components.dlrg_duelmen.modules.divera.service import _prepare_data

    entry = divera_entry(hass)
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, "divera_123456")}
    )
    alarm = er.async_get(hass).async_get_or_create(
        "event",
        DOMAIN,
        "divera_123456_alarm_77",
        suggested_object_id="renamed_alarm",
        config_entry=entry,
        device_id=device.id,
    )
    api = MagicMock()
    coordinator = fake_coordinator(raw_divera()["data"], api=api)
    hass.data["dlrg_duelmen_divera"] = {"11111": {"coordinator": {"123456": coordinator}}}
    data, actual_coordinator, actual_api = _prepare_data(
        hass, {"entity_id": [alarm.entity_id], "alarm_id": alarm.entity_id}
    )
    assert data["alarm_id"] == [77] and data["device_id"] == device.id
    assert actual_coordinator is coordinator and actual_api is api


async def test_groupalarm_reconfigure_uses_correct_entry_context(hass):
    entry = ga_entry(hass)
    with (
        patch(
            GA_API + ".get_organizations", new=AsyncMock(return_value=[{"id": 42, "name": "Test"}])
        ),
        patch(GA_API + ".get_user", new=AsyncMock(return_value={"id": 1})),
        patch("custom_components.dlrg_duelmen.async_setup_entry", new=AsyncMock(return_value=True)),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
        )
        assert result["step_id"] == "groupalarm_reauth_confirm"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"api_token": "replacement"}
        )
        assert result["reason"] == "reconfigure_successful"
        assert entry.data["api_token"] == "replacement"
