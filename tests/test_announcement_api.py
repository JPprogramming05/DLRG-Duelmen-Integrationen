"""Exercise the real authenticated WebSocket and public token-audio routes."""

import asyncio
import time
from unittest.mock import patch

import pytest
from homeassistant.setup import async_setup_component

from custom_components.samsungtv_mdc.announcements import DATA_KEY
from custom_components.samsungtv_mdc.const import DOMAIN

PROFILE = {
    "name": "Raum",
    "speakers": ["media_player.sonos"],
    "tts_entity": "tts.piper",
    "text": "Test",
    "audio_base_url": "http://ha.test:8123",
}


@pytest.fixture
async def api_manager(hass):
    hass.states.async_set("media_player.sonos", "idle", {"supported_features": 1049088})
    hass.states.async_set("tts.piper", "unknown")
    assert await async_setup_component(hass, DOMAIN, {})
    manager = hass.data[DATA_KEY]
    await manager.async_enable()
    return manager


async def test_profile_websocket_roundtrip_and_subscription(hass, api_manager, hass_ws_client):
    client = await hass_ws_client(hass)
    await client.send_json({"id": 1, "type": "dlrg_duelmen/announcements/save", "profile": PROFILE})
    result = await client.receive_json()
    assert result["success"]
    profile = result["result"]
    assert profile["name"] == "Raum"
    assert not profile["automatic"]
    await client.send_json({"id": 2, "type": "dlrg_duelmen/announcements/subscribe"})
    assert (await client.receive_json())["success"]
    event = await client.receive_json()
    assert event["event"]["profiles"][0]["id"] == profile["id"]
    await client.send_json(
        {
            "id": 3,
            "type": "dlrg_duelmen/announcements/delete",
            "profile_id": profile["id"],
            "expected_revision": profile["revision"],
        }
    )
    messages = [await client.receive_json(), await client.receive_json()]
    assert any(m.get("type") == "event" and not m["event"]["profiles"] for m in messages)
    assert any(m.get("id") == 3 and m.get("success") for m in messages)
    await client.close()
    await hass.async_block_till_done()
    assert not api_manager.listeners


async def test_non_admin_cannot_edit_or_use_uncontrolled_profiles(
    hass, api_manager, hass_ws_client, hass_read_only_user
):
    p = await api_manager.async_save_profile(PROFILE)
    refresh = await hass.auth.async_create_refresh_token(hass_read_only_user, "https://test.local")
    token = hass.auth.async_create_access_token(refresh)
    client = await hass_ws_client(hass, token)
    await client.send_json({"id": 1, "type": "dlrg_duelmen/announcements/save", "profile": PROFILE})
    assert not (await client.receive_json())["success"]
    await client.send_json({"id": 2, "type": "dlrg_duelmen/announcements/get"})
    assert (await client.receive_json())["result"]["profiles"] == []
    await client.send_json(
        {"id": 3, "type": "dlrg_duelmen/announcements/send", "profile_id": p["id"]}
    )
    assert not (await client.receive_json())["success"]
    await client.close()


async def test_public_audio_route_needs_exact_live_token_and_supports_head(
    hass, api_manager, hass_client_no_auth
):
    token = "test-token-value"
    api_manager.audio[token] = (time.monotonic() + 300, b"RIFF0123456789")
    client = await hass_client_no_auth()
    response = await client.get(
        f"/api/dlrg_duelmen/announcement/{token}.wav", headers={"Range": "bytes=4-7"}
    )
    assert response.status == 206
    assert await response.read() == b"0123"
    head = await client.head(f"/api/dlrg_duelmen/announcement/{token}.wav")
    assert head.status == 200
    assert head.headers["Content-Type"] == "audio/wav"
    assert (await client.get("/api/dlrg_duelmen/announcement/not-a-real-token.wav")).status == 404
    api_manager._drop_audio(token)
    assert (await client.get(f"/api/dlrg_duelmen/announcement/{token}.wav")).status == 404


async def test_preview_websocket_does_not_dispatch_and_can_be_sent_explicitly(
    hass, api_manager, hass_ws_client
):
    p = await api_manager.async_save_profile(PROFILE)
    client = await hass_ws_client(hass)

    async def prepare(profile, text, gong_only=False):
        token = "preview-test-token"
        api_manager.audio[token] = (time.monotonic() + 300, b"RIFFfake")
        return token, 2.0

    with (
        patch.object(api_manager, "_prepare_audio", side_effect=prepare),
        patch.object(api_manager, "_play") as play,
    ):
        await client.send_json(
            {
                "id": 1,
                "type": "dlrg_duelmen/announcements/preview",
                "profile_id": p["id"],
                "message": "Vorhören",
            }
        )
        result = await client.receive_json()
        assert result["success"]
        assert result["result"]["text"] == "Vorhören"
        play.assert_not_called()
        api_manager.worker = asyncio.create_task(asyncio.Event().wait())
        await client.send_json(
            {
                "id": 2,
                "type": "dlrg_duelmen/announcements/send",
                "profile_id": p["id"],
                "message": "Vorhören",
                "preview_id": result["result"]["preview_id"],
            }
        )
        assert (await client.receive_json())["success"]
        job = api_manager.queue.get_nowait()
        api_manager.queue.task_done()
        assert job.preview_id == result["result"]["preview_id"]
        assert job.text == "Vorhören"
    await client.close()
