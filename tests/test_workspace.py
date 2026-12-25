"""Permanent archive, calendar subscriptions, UI flows and access boundaries."""

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import voluptuous as vol
from homeassistant.components import frontend
from homeassistant.core import ServiceRegistry
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dlrg_duelmen.appointments import (
    AppointmentCoordinator,
    AppointmentReader,
    normalized_url,
    parse_ics,
)
from custom_components.dlrg_duelmen.const import DOMAIN
from custom_components.dlrg_duelmen.statistics import (
    StatisticsCoordinator,
    category_rules,
    historical_alarms,
    matches,
)
from custom_components.dlrg_duelmen.workspace import PANEL, RUNTIMES


def source_entry(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, title="DIVERA", data={"module": "divera", "cluster_id": "7"}
    )
    entry.add_to_hass(hass)
    return entry


def stats_entry(hass, source):
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Jahresstatistik",
        version=1,
        minor_version=1,
        data={
            "module": "statistics",
            "sources": [source.entry_id],
            "exclude_probes": True,
            "show_panel": True,
        },
    )
    entry.add_to_hass(hass)
    return entry


def source_data(hass, alarms):
    coordinator = MagicMock()
    coordinator.last_update_success = True
    coordinator.async_add_listener.return_value = MagicMock()
    coordinator.data = {"alarm": {"items": alarms}}
    hass.data["dlrg_duelmen_divera"] = {"7": {"coordinator": {"u": coordinator}}}
    return coordinator


async def test_archive_imports_closed_alarms_excludes_tests_and_survives_reload(
    hass, hass_storage, freezer
):
    freezer.move_to("2026-12-25T12:00:00Z")
    await hass.config.async_update(time_zone="Europe/Berlin")
    source = source_entry(hass)
    entry = stats_entry(hass, source)
    upstream = source_data(
        hass,
        {
            "1": {"title": "Probealarm", "date": 1735732800, "closed": True},
            "2": {"title": "Wasserrettung", "date": 1798192800, "closed": True},
        },
    )
    runtime = StatisticsCoordinator(hass, entry)
    await runtime._async_setup()
    await runtime.async_refresh()
    assert runtime.report(2025)["excluded_probes"] == 1
    assert runtime.report(2025)["total"] == 0
    assert runtime.report(2026)["total"] == 1
    assert runtime.report(2026)["categories"] == {"Wasserrettung": 1}
    assert len(runtime.archive["records"]) == 2
    raw = str(runtime.archive)
    assert "Probealarm" not in raw and "Wasserrettung" not in raw.replace(
        "'category': 'Wasserrettung'", ""
    )
    await runtime.async_refresh()
    assert runtime.report(2026)["total"] == 1
    runtime._stop()
    # No automatic deletion when the upstream forgets old alarms or the year changes.
    upstream.data = {"alarm": {"items": {}}}
    freezer.move_to("2027-01-01T10:00:00Z")
    restored = StatisticsCoordinator(hass, entry)
    await restored._async_setup()
    await restored.async_refresh()
    assert restored.report(2026)["total"] == 1
    assert restored.report(2027)["total"] == 0
    restored.settings["exclude_probes"] = False
    assert restored.report(2025)["total"] == 1
    assert "2026-12-25;divera;Wasserrettung;1" in restored.export_csv(2026)
    restored._stop()


async def test_archive_uses_local_calendar_year_and_preserves_failed_write(hass, freezer):
    freezer.move_to("2027-01-02T00:00:00Z")
    await hass.config.async_update(time_zone="Europe/Berlin")
    source = source_entry(hass)
    entry = stats_entry(hass, source)
    source_data(hass, {"newyear": {"title": "TH", "date": "2026-12-31T23:30:00Z", "closed": True}})
    runtime = StatisticsCoordinator(hass, entry)
    await runtime._async_setup()
    with patch.object(runtime.store, "async_save", new=AsyncMock(side_effect=OSError("disk"))):
        with pytest.raises(OSError):
            await runtime._async_update_data()
    assert runtime._dirty
    with patch.object(runtime.store, "async_save", new=AsyncMock()) as save:
        result = await runtime._async_update_data()
        save.assert_awaited_once()
    assert (
        result["year"] == 2027
        and runtime.report(2027)["total"] == 1
        and runtime.report(2026)["total"] == 0
    )
    runtime._stop()


async def test_invalid_archive_is_not_overwritten(hass):
    source = source_entry(hass)
    entry = stats_entry(hass, source)
    runtime = StatisticsCoordinator(hass, entry)
    with (
        patch.object(runtime.store, "async_load", new=AsyncMock(return_value={"bad": "data"})),
        patch.object(runtime.store, "async_save", new=AsyncMock()) as save,
    ):
        with pytest.raises(ValueError):
            await runtime._async_setup()
    save.assert_not_awaited()
    runtime._stop()


@pytest.mark.parametrize(
    "keyword,term,expected",
    [
        ("PROBE", "Probe", True),
        ("Funkprobe", "Funkprobe", True),
        ("Probealarm Wasser", "Probealarm", True),
        ("Probenentnahme", "Probe", False),
        ("Wasserprobe", "Probe", False),
        ("Übung", "Uebung", True),
        ("Projekt", "JET", False),
        ("JET-Treffen", "JET", True),
    ],
)
def test_keyword_matching_has_word_boundaries(keyword, term, expected):
    assert matches(keyword, term) is expected


def test_categories_are_validated():
    assert category_rules("Boot = Wasserrettung, Tauchen")[0][0] == "Boot"
    with pytest.raises(ValueError):
        category_rules("Missing separator")


async def test_duplicate_divera_users_and_missing_timestamps(hass, freezer):
    freezer.move_to("2026-12-25T12:00:00Z")
    source = source_entry(hass)
    entry = stats_entry(hass, source)
    upstream = source_data(
        hass,
        {"1": {"title": "TH", "date": 1798192800}, "bad": {"title": "test", "date": "invalid"}},
    )
    hass.data["dlrg_duelmen_divera"]["7"]["coordinator"]["second"] = upstream
    runtime = StatisticsCoordinator(hass, entry)
    await runtime.async_refresh()
    assert (
        runtime.report(2026)["total"] == 1 and runtime.report(2026)["invalid_timestamp_count"] == 1
    )
    upstream.last_update_success = False
    upstream.data = {}
    await runtime.async_refresh()
    assert runtime.report(2026)["total"] == 1
    assert not all(status["available"] for status in runtime.source_status.values())
    runtime._stop()


def test_groupalarm_history_includes_closed_alarms():
    entry = MagicMock()
    entry.data = {"module": "groupalarm"}
    coordinator = MagicMock()
    coordinator.data = {
        "organizations": {
            42: {
                "alarms": [
                    {
                        "id": 1,
                        "startDate": "2025-01-01T12:00:00Z",
                        "endDate": "2025-01-01T13:00:00Z",
                    }
                ],
                "latest_alarm": {"id": 1, "event": {"name": "TH"}},
            }
        }
    }
    data = list(historical_alarms(entry, coordinator))
    assert len(data) == 1 and data[0]["keyword"] == "TH"


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc/passwd",
        "https://user:password@example.org/calendar",
        "ftp://example.org/a.ics",
        "invalid",
    ],
)
def test_private_calendar_url_validation(url):
    with pytest.raises(ValueError):
        normalized_url(url)
    assert normalized_url("webcal://example.org/a.ics") == "https://example.org/a.ics"


def test_ical_recurring_events_exceptions_all_day_and_cancellations():
    from zoneinfo import ZoneInfo

    ics = """BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//DLRG Tests//DE\nBEGIN:VEVENT\nUID:series\nDTSTAMP:20260101T100000Z\nDTSTART:20270107T163000Z\nDTEND:20270107T183000Z\nRRULE:FREQ=WEEKLY;COUNT=3\nEXDATE:20270114T163000Z\nSUMMARY:JET Funk\nLOCATION:Schulungsraum\nEND:VEVENT\nBEGIN:VEVENT\nUID:all-day\nDTSTAMP:20260101T100000Z\nDTSTART;VALUE=DATE:20270108\nDTEND;VALUE=DATE:20270109\nSUMMARY:JET Aktionstag\nEND:VEVENT\nBEGIN:VEVENT\nUID:cancelled\nDTSTAMP:20260101T100000Z\nDTSTART:20270109T100000Z\nDTEND:20270109T120000Z\nSTATUS:CANCELLED\nSUMMARY:JET abgesagt\nEND:VEVENT\nEND:VCALENDAR"""
    data = parse_ics(
        ics,
        datetime(2027, 1, 1, tzinfo=UTC),
        datetime(2027, 2, 1, tzinfo=UTC),
        ZoneInfo("Europe/Berlin"),
    )
    assert len(data) == 3
    assert [item["title"] for item in data].count("JET Funk") == 2
    assert next(item for item in data if item["title"] == "JET Aktionstag")["all_day"]


async def test_native_calendar_queries_future_range_and_keeps_stale_data(hass, freezer):
    freezer.move_to("2026-12-25T10:00:00Z")
    hass.states.async_set("calendar.wachplan", "off")
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="JET",
        data={
            "module": "jet",
            "source_type": "calendar",
            "calendar_entity": "calendar.wachplan",
            "title_filter": "JET",
        },
    )
    entry.add_to_hass(hass)
    events = [
        {
            "summary": "Anderer Termin",
            "start": "2026-12-26T17:00:00+01:00",
            "end": "2026-12-26T19:00:00+01:00",
        },
        {
            "summary": "JET Funk",
            "start": "2027-01-07T17:30:00+01:00",
            "end": "2027-01-07T19:30:00+01:00",
        },
    ]
    runtime = AppointmentCoordinator(hass, entry)
    with patch.object(
        ServiceRegistry,
        "async_call",
        new=AsyncMock(return_value={"calendar.wachplan": {"events": events}}),
    ) as call:
        await runtime.async_refresh()
    assert runtime.data["next_event"]["title"] == "JET Funk"
    assert call.call_args.args[1] == "get_events" and call.call_args.kwargs["return_response"]
    runtime.last_fetch = None
    with patch.object(
        runtime.reader, "async_read", new=AsyncMock(side_effect=RuntimeError("SECRET-URL"))
    ):
        await runtime.async_refresh()
    assert not runtime.last_update_success and runtime.data["next_event"]["title"] == "JET Funk"


async def test_ics_feed_does_not_log_secret_url_and_is_size_bounded(hass, caplog):
    reader = AppointmentReader(
        hass, {"source_type": "ical", "ics_url": "https://example.org/private?token=SECRET"}
    )
    entry = MockConfigEntry(domain=DOMAIN, title="JET", data={"module": "jet", **reader.settings})
    runtime = AppointmentCoordinator(hass, entry)
    with patch.object(
        runtime.reader, "async_read", new=AsyncMock(side_effect=ValueError("SECRET"))
    ):
        await runtime.async_refresh()
    assert "SECRET" not in caplog.text
    assert not runtime.last_update_success


async def test_new_flows_and_profile_options(hass):
    source = source_entry(hass)
    with patch(
        "custom_components.dlrg_duelmen.async_setup_entry", new=AsyncMock(return_value=True)
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "statistics"}
        )
        defaults = {
            key.schema: key.default()
            for key in result["data_schema"].schema
            if key.default is not vol.UNDEFINED
        }
        assert defaults["exclude_probes"] is True
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**defaults, "name": "Statistik", "sources": [source.entry_id]}
        )
        assert result["type"] == "create_entry" and result["data"]["module"] == "statistics"
        options = await hass.config_entries.options.async_init(result["result"].entry_id)
        assert options["step_id"] == "statistics_options"


async def test_profile_entities_panel_and_websocket_permissions(hass, hass_ws_client):
    # Integration setup performs real resource and websocket registration.
    assert await async_setup_component(hass, DOMAIN, {})
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="JET",
        version=1,
        minor_version=1,
        data={
            "module": "jet",
            "source_type": "ical",
            "ics_url": "https://example.org/?token=PRIVATE",
            "title_filter": "JET",
            "show_panel": True,
        },
    )
    entry.add_to_hass(hass)
    events = [
        {
            "title": "JET Funk",
            "start": "2099-01-01T17:30:00+01:00",
            "end": "2099-01-01T19:30:00+01:00",
            "all_day": False,
            "description": "",
            "location": "Wache",
        }
    ]
    with patch.object(AppointmentReader, "async_read", new=AsyncMock(return_value=events)):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert PANEL in hass.data[frontend.DATA_PANELS]
        entity = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)[0]
        assert hass.states.get(entity.entity_id).attributes["appointment_tracker"]
        ws = await hass_ws_client(hass)
        await ws.send_json({"id": 1, "type": "dlrg_duelmen/workspace/profiles"})
        result = await ws.receive_json()
        assert result["success"] and "PRIVATE" not in str(result)
        assert result["result"]["profiles"][0]["has_calendar_url"]
        await ws.send_json(
            {
                "id": 2,
                "type": "dlrg_duelmen/workspace/configure",
                "entity_id": entity.entity_id,
                "settings": {"title_filter": ""},
            }
        )
        result = await ws.receive_json()
        assert result["success"]
        await hass.async_block_till_done()
        assert entry.options["title_filter"] == ""
        await ws.close()
        assert await hass.config_entries.async_unload(entry.entry_id)
        assert PANEL not in hass.data[frontend.DATA_PANELS]
        assert not hass.data[RUNTIMES]


async def test_real_statistics_setup_readonly_ws_and_archive_retained(
    hass, hass_storage, hass_ws_client, hass_read_only_access_token, hass_read_only_user, freezer
):
    assert await async_setup_component(hass, DOMAIN, {})
    source = source_entry(hass)
    source_data(hass, {"1": {"title": "TH", "date": 1798192800, "closed": True}})
    entry = stats_entry(hass, source)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    assert len(entities) == 3
    year_entity = next(e.entity_id for e in entities if e.unique_id.endswith("_year"))
    assert hass.states.get(year_entity).state == "1"
    ws = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await ws.send_json({"id": 1, "type": "dlrg_duelmen/workspace/profiles"})
    result = await ws.receive_json()
    assert result["success"] and "settings" not in result["result"]["profiles"][0]
    await ws.send_json(
        {"id": 2, "type": "dlrg_duelmen/workspace/report", "entity_id": year_entity, "year": 2026}
    )
    result = await ws.receive_json()
    assert result["success"] and result["result"]["total"] == 1
    await ws.send_json(
        {
            "id": 3,
            "type": "dlrg_duelmen/workspace/configure",
            "entity_id": year_entity,
            "settings": {"exclude_probes": False},
        }
    )
    result = await ws.receive_json()
    assert not result["success"]
    with patch.object(type(hass_read_only_user.permissions), "check_entity", return_value=False):
        await ws.send_json(
            {
                "id": 4,
                "type": "dlrg_duelmen/workspace/report",
                "entity_id": year_entity,
                "year": 2026,
            }
        )
        result = await ws.receive_json()
        assert not result["success"]
        await ws.send_json({"id": 5, "type": "dlrg_duelmen/workspace/profiles"})
        result = await ws.receive_json()
        assert result["result"]["profiles"] == []
    await ws.close()
    assert await hass.config_entries.async_unload(entry.entry_id)
    # Removing a profile never invokes Store.async_remove; archive still exists.
    key = f"dlrg_duelmen.statistics.{entry.entry_id}"
    assert hass_storage[key]["data"]["records"]
    assert await hass.config_entries.async_remove(entry.entry_id)
    assert hass_storage[key]["data"]["records"]


async def test_ical_http_reader_limits_body_and_parses_subscribed_calendar(
    hass, aiohttp_server, socket_enabled, freezer
):
    from aiohttp import web

    freezer.move_to("2026-12-25T12:00:00Z")
    ics = "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:-//DLRG Tests//DE\nBEGIN:VEVENT\nUID:one\nDTSTAMP:20260101T100000Z\nDTSTART:20270107T163000Z\nDTEND:20270107T183000Z\nSUMMARY:JET Funk\nEND:VEVENT\nEND:VCALENDAR"

    async def calendar(request):
        return web.Response(text=ics, content_type="text/calendar")

    async def oversized(request):
        return web.Response(body=b"X" * (3 * 1024 * 1024))

    app = web.Application()
    app.router.add_get("/feed.ics", calendar)
    app.router.add_get("/large.ics", oversized)
    server = await aiohttp_server(app)
    reader = AppointmentReader(
        hass, {"source_type": "ical", "ics_url": str(server.make_url("/feed.ics"))}
    )
    events = await reader.async_read()
    assert len(events) == 1 and events[0]["title"] == "JET Funk"
    reader.settings["ics_url"] = str(server.make_url("/large.ics"))
    with pytest.raises(ValueError):
        await reader.async_read()


async def test_ical_setup_and_options_keep_existing_secret_and_allow_no_sidebar(hass):
    with (
        patch("custom_components.dlrg_duelmen.async_setup_entry", new=AsyncMock(return_value=True)),
        patch(
            "custom_components.dlrg_duelmen.async_unload_entry", new=AsyncMock(return_value=True)
        ),
        patch.object(AppointmentReader, "async_read", new=AsyncMock(return_value=[])),
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "jet"}
        )
        assert result["step_id"] == "jet"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "jet_ical"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "name": "JET",
                "ics_url": "https://example.org/feed?token=PRIVATE",
                "title_filter": "JET",
                "show_panel": False,
            },
        )
        assert result["type"] == "create_entry" and result["data"]["module"] == "jet"
        entry = result["result"]
        options = await hass.config_entries.options.async_init(entry.entry_id)
        key = next(key for key in options["data_schema"].schema if key.schema == "ics_url")
        assert key.default is vol.UNDEFINED
        result = await hass.config_entries.options.async_configure(
            options["flow_id"], {"title_filter": "", "show_panel": False, "ics_url": ""}
        )
        assert result["type"] == "create_entry"
        assert entry.options["ics_url"] == "https://example.org/feed?token=PRIVATE"
        assert not entry.options["show_panel"] and entry.options["title_filter"] == ""
