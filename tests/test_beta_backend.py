"""Exercise the real Rust process, HA permissions and seamless fallback to 0.3.2 logic."""

import asyncio
import os
import socket
import subprocess
import time
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from zoneinfo import ZoneInfo

import aiohttp
import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dlrg_duelmen.alarm import EVENT_ALARM, AlarmCoordinator
from custom_components.dlrg_duelmen.beta_backend import (
    DATA,
    BetaBackend,
    normalized_url,
    validate_result,
)
from custom_components.dlrg_duelmen.const import DOMAIN
from custom_components.dlrg_duelmen.statistics import StatisticsCoordinator

TOKEN = "a" * 64
BINARY = Path(__file__).parents[1] / "dlrg_duelmen_beta/target/debug/dlrg-duelmen-service"


@pytest.fixture
async def rust_service(socket_enabled):
    if not BINARY.exists():
        pytest.fail("Run cargo build --manifest-path dlrg_duelmen_beta/Cargo.toml first")
    with socket.socket() as reserve:
        reserve.bind(("127.0.0.1", 0))
        port = reserve.getsockname()[1]
    process = subprocess.Popen(
        [str(BINARY)],
        env={**os.environ, "DLRG_BACKEND_TOKEN": TOKEN, "DLRG_BACKEND_BIND": f"127.0.0.1:{port}"},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    url = f"http://127.0.0.1:{port}"

    def ready():
        # Kernel sleep works even when the calendar-year test freezes monotonic time.
        for _ in range(100):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                    return
            except OSError:
                if process.poll() is not None:
                    raise RuntimeError("Rust service exited before listening")
                time.sleep(0.02)
        raise RuntimeError("Rust service did not start")

    try:
        await asyncio.to_thread(ready)
        async with aiohttp.ClientSession() as session:
            async with session.get(url + "/health") as response:
                assert (await response.json())["protocol"] == 1
        yield url, process
    finally:
        process.terminate()
        await asyncio.to_thread(process.wait, 5)


async def attach_backend(hass, url):
    client = BetaBackend(hass)
    hass.data[DATA] = client
    await client.configure({"enabled": True, "url": url, "token": TOKEN})
    return client


def providers(hass):
    source = MockConfigEntry(
        domain=DOMAIN, title="DIVERA", data={"module": "divera", "cluster_id": "7"}
    )
    source.add_to_hass(hass)
    upstream = MagicMock()
    upstream.last_update_success = True
    upstream.async_add_listener.return_value = MagicMock()
    upstream.data = {"alarm": {"items": {}}}
    hass.data["dlrg_duelmen_divera"] = {"7": {"coordinator": {"u": upstream}}}
    return source, upstream


async def test_real_transport_requires_token_and_protocol(hass, rust_service):
    url, _ = rust_service
    async with aiohttp.ClientSession() as session:
        payload = {"protocol": 1, "operation": "alarms", "payload": {}}
        async with session.post(url + "/v1/evaluate", json=payload) as response:
            assert response.status == 401
        payload["protocol"] = 2
        async with session.post(
            url + "/v1/evaluate", json=payload, headers={"Authorization": "Bearer " + TOKEN}
        ) as response:
            assert response.status == 400
    client = await attach_backend(hass, url)
    assert client.engine == "rust"
    assert TOKEN not in str(client.status(True))
    assert "url" not in client.status(False)


async def test_real_alarm_sequence_survives_mode_switch_and_service_loss(hass, rust_service):
    url, process = rust_service
    client = await attach_backend(hass, url)
    source, upstream = providers(hass)
    profile = MockConfigEntry(
        domain=DOMAIN,
        title="Alarmdisplay",
        data={"module": "alarmdisplay", "sources": [source.entry_id]},
    )
    profile.add_to_hass(hass)
    dr.async_get(hass).async_get_or_create(
        config_entry_id=profile.entry_id, identifiers={(DOMAIN, f"alarmdisplay_{profile.entry_id}")}
    )
    runtime = AlarmCoordinator(hass, profile)
    events = []
    hass.bus.async_listen(EVENT_ALARM, lambda event: events.append(event.data["type"]))

    async def refresh():
        runtime.async_set_updated_data(await runtime._async_update_data())
        await hass.async_block_till_done()

    await refresh()
    assert runtime.data["backend_engine"] == "rust"
    upstream.data["alarm"]["items"]["1"] = {
        "title": "Wasserrettung",
        "text": "Übung",
        "date": 1798192800,
        "closed": False,
    }
    await refresh()
    assert sorted(events) == ["alarm_active", "alarm_received"]
    # Switching engines carries the same previous state; no replay.
    await client.configure({"enabled": False})
    await refresh()
    assert runtime.data["backend_engine"] == "python"
    await client.configure({"enabled": True})
    await refresh()
    assert sorted(events) == ["alarm_active", "alarm_received"]
    upstream.data["alarm"]["items"]["1"]["title"] = "TH"
    await refresh()
    assert events[-1] == "alarm_updated"
    # Stop the real process; failure must not clear a known alarm or replay it.
    process.terminate()
    await asyncio.to_thread(process.wait, 5)
    await refresh()
    assert runtime.data["backend_engine"] == "python_fallback"
    assert len(runtime.data["incidents"]) == 1
    assert sorted(events) == ["alarm_active", "alarm_received", "alarm_updated"]
    upstream.last_update_success = False
    upstream.data["alarm"]["items"].clear()
    await refresh()
    assert runtime.data["incidents"][0]["stale"]
    assert "alarms_cleared" not in events
    upstream.last_update_success = True
    await refresh()
    assert events[-1] == "alarms_cleared"
    assert client.failures == 1  # Backoff suppresses repeated failing requests.
    runtime._stop()


async def test_rust_archive_report_export_and_python_rollback_match(
    hass, hass_storage, monkeypatch, rust_service
):
    fixed = datetime(2027, 1, 2, tzinfo=UTC)
    monkeypatch.setattr("homeassistant.util.dt.utcnow", lambda: fixed)
    monkeypatch.setattr(
        "homeassistant.util.dt.now",
        lambda time_zone=None: fixed.astimezone(time_zone or ZoneInfo("Europe/Berlin")),
    )
    await hass.config.async_update(time_zone="Europe/Berlin")
    url, _ = rust_service
    client = await attach_backend(hass, url)
    source, upstream = providers(hass)
    upstream.data["alarm"]["items"] = {
        "1": {"title": "Probealarm", "date": 1735732800, "closed": True},
        "2": {"title": "TH", "date": "2026-12-31T23:30:00Z", "closed": True},
        "3": {"title": "Wasserrettung", "date": 1798192800, "closed": True},
        "4": {"title": "ÜBUNG", "date": 1798192900, "closed": True},
        "5": {"title": "Unsinn", "date": "invalid", "closed": True},
    }
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Statistik",
        data={"module": "statistics", "sources": [source.entry_id]},
    )
    entry.add_to_hass(hass)
    runtime = StatisticsCoordinator(hass, entry)
    await runtime._async_setup()
    first = await runtime._async_update_data()
    assert first["backend_engine"] == "rust"
    assert first["total"] == 1
    assert runtime.archive["records"]["divera:7:2"]["at"] == "2026-12-31T23:30:00+00:00"
    assert runtime._invalid_ids == {"divera:7:5"}
    for year in (2025, 2026, 2027):
        result = await runtime.async_report(year)
        result.pop("backend_engine")
        assert result == runtime.report(year)
        assert await runtime.async_export_csv(year) == runtime.export_csv(year)
    raw_archive = deepcopy(runtime.archive)
    assert "keyword" not in str(raw_archive)
    key = f"dlrg_duelmen.statistics.{entry.entry_id}"
    assert hass_storage[key]["version"] == 1
    assert hass_storage[key]["data"] == raw_archive
    # With no Rust service, the original v1 reader consumes the exact same archive.
    await client.configure({"enabled": False})
    restored = StatisticsCoordinator(hass, entry)
    await restored._async_setup()
    assert restored.archive == raw_archive
    await restored._async_update_data()
    assert restored.archive == raw_archive
    for year in (2025, 2026, 2027):
        assert restored.report(year) == runtime.report(year)
    runtime._stop()
    restored._stop()


async def test_backend_rejects_bad_reply_and_recovers_without_secret_logs(hass, caplog):
    client = BetaBackend(hass)
    client.config = {"enabled": True, "url": "http://test", "token": TOKEN}
    payload = {
        "incidents": [],
        "source_status": {},
        "previous": [],
        "unprimed": [],
        "started": False,
    }
    with patch.object(client, "_request", new=AsyncMock(side_effect=ValueError(TOKEN))):
        assert await client.request("alarms", payload) is None
    assert TOKEN not in caplog.text
    client.retry_after = 0
    result = {
        "data": {
            "incidents": [],
            "source_status": {},
            "all_available": False,
            "status": "unavailable",
            "alarm_display": True,
        },
        "events": [],
    }
    with patch.object(client, "_request", new=AsyncMock(return_value=result)):
        assert await client.request("alarms", payload) == result
    assert client.engine == "rust" and client.last_error is None


async def test_beta_config_is_separate_and_admin_only(
    hass, hass_ws_client, hass_read_only_access_token
):
    assert await async_setup_component(hass, DOMAIN, {})
    client = hass.data[DATA]
    client.config["token"] = TOKEN
    client.config["url"] = "http://private-host:8099"
    ws = await hass_ws_client(hass, access_token=hass_read_only_access_token)
    await ws.send_json({"id": 1, "type": "dlrg_duelmen/beta/status"})
    result = await ws.receive_json()
    assert result["success"]
    assert "private-host" not in str(result) and TOKEN not in str(result)
    await ws.send_json({"id": 2, "type": "dlrg_duelmen/beta/configure", "enabled": False})
    assert not (await ws.receive_json())["success"]
    await ws.close()
    with patch.object(client.store, "async_save", new=AsyncMock(side_effect=OSError)):
        with pytest.raises(OSError):
            await client.configure({"enabled": False})
    assert client.config["token"] == TOKEN


@pytest.mark.parametrize(
    "url",
    [
        "file:///data",
        "http://user:pass@host",
        "https://host/path",
        "https://host?key=secret",
        "http://host:99999",
    ],
)
def test_backend_urls_reject_paths_credentials_and_bad_ports(url):
    with pytest.raises(ValueError):
        normalized_url(url)


def test_reply_validation_refuses_archive_deletion():
    payload = {
        "archive": {"records": {"old": {}}, "bindings": {}, "created_at": "x"},
        "year": 2026,
        "entry_id": "a",
    }
    with pytest.raises(ValueError):
        validate_result(
            "statistics",
            payload,
            {
                "archive": {"records": {}, "bindings": {}, "created_at": "x"},
                "changed": True,
                "invalid_ids": [],
                "report": {},
            },
        )
