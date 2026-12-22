"""Announcement profile persistence, GroupAlarm routing, ACLs and real audio generation."""

import asyncio
import io
import wave
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from aiohttp import web
from homeassistant.components import tts
from homeassistant.components.media_player import MediaPlayerEntityFeature as Feature
from homeassistant.core import Context, State
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.setup import async_setup_component

from custom_components.samsungtv_mdc.announcement_audio import (
    GONG_IDS,
    RATE,
    decode_speech,
    load_gongs,
    make_wav,
)
from custom_components.samsungtv_mdc.announcements import (
    AnnouncementAudioView,
    AnnouncementManager,
    Job,
    clean_profile,
    render_message,
)

RAW = {
    "name": "Schulung",
    "speakers": ["media_player.sonos"],
    "tts_entity": "tts.piper",
    "text": "Achtung: {meldung}",
    "groupalarm_entity": "sensor.groupalarm_einsatz",
    "message_attribute": "meldung",
}


@pytest.fixture
async def manager(hass):
    hass.states.async_set(
        "media_player.sonos",
        "idle",
        {
            "supported_features": int(
                Feature.PLAY_MEDIA | Feature.MEDIA_ANNOUNCE | Feature.VOLUME_SET
            ),
            "volume_level": 0.2,
        },
    )
    hass.states.async_set("tts.piper", "unknown")
    hass.states.async_set("sensor.groupalarm_einsatz", "idle", {"meldung": "kein einsatz"})
    m = AnnouncementManager(hass)
    await m.async_initialize()
    yield m
    await m.async_disable()


def test_five_gongs_have_valid_distinct_pcm():
    gongs = load_gongs()
    assert len(gongs) == 6
    assert len(set(gongs.values())) == 6
    for slug in GONG_IDS:
        wav, duration = make_wav(gongs[slug], b"")
        assert 0.5 < duration < 3
        with wave.open(io.BytesIO(wav)) as reader:
            assert (reader.getnchannels(), reader.getsampwidth(), reader.getframerate()) == (
                1,
                2,
                RATE,
            )


async def test_profile_save_survives_reload_and_defaults_to_no_automation(manager, hass):
    p = await manager.async_save_profile(RAW)
    assert not p["automatic"]
    other = AnnouncementManager(hass)
    await other.async_initialize()
    assert other.profiles[p["id"]] == p
    with pytest.raises(ServiceValidationError, match="inzwischen"):
        await manager.async_save_profile(RAW, p["id"], p["revision"] - 1)
    await manager.async_delete_profile(p["id"], p["revision"])
    assert not manager.profiles


@pytest.mark.parametrize(
    "bad",
    [
        {"speakers": ["sensor.groupalarm_einsatz"]},
        {"tts_entity": "tts.missing"},
        {"gong": "does-not-exist"},
        {"volume": 1.2},
        {"automatic": True, "groupalarm_entity": ""},
        {"audio_base_url": "http://user:password@ha.test:8123"},
    ],
)
async def test_invalid_profiles_are_rejected(manager, hass, bad):
    with pytest.raises(ServiceValidationError):
        clean_profile(hass, {**RAW, **bad})


async def test_groupalarm_template_uses_selected_attribute(manager, hass):
    p = clean_profile(hass, RAW)
    state = State(
        "sensor.groupalarm_einsatz", "Alarm", {"meldung": "Wasserrettung", "ort": "Silbersee"}
    )
    assert render_message(p, state, use_groupalarm=True) == "Achtung: Wasserrettung"
    assert render_message(p, state, "{meldung}, Ort {ort}", True) == "Wasserrettung, Ort Silbersee"
    assert render_message(p, None, "Unabhängige Ansage", False) == "Unabhängige Ansage"
    with pytest.raises(ServiceValidationError):
        render_message(p, state, "{meldung.__class__}", True)
    with pytest.raises(ServiceValidationError):
        render_message(p, State(state.entity_id, "unavailable"), use_groupalarm=True)


async def test_groupalarm_automation_is_server_side_and_not_replayed(manager, hass):
    await manager.async_save_profile({**RAW, "automatic": True, "cooldown": 0})
    with patch.object(manager, "_enqueue", return_value="job") as enqueue:
        await manager.async_enable()
        hass.states.async_set("sensor.groupalarm_einsatz", "Alarm", {"meldung": "Übung eins"})
        await hass.async_block_till_done()
        assert enqueue.call_count == 1
        assert enqueue.call_args.args[1] == "Achtung: Übung eins"
        hass.states.async_set(
            "sensor.groupalarm_einsatz", "Alarm", {"meldung": "Übung eins", "unrelated": "changed"}
        )
        await hass.async_block_till_done()
        assert enqueue.call_count == 1
        hass.states.async_set("sensor.groupalarm_einsatz", "idle", {"meldung": "kein einsatz"})
        await hass.async_block_till_done()
        assert enqueue.call_count == 1
        hass.states.async_set("sensor.groupalarm_einsatz", "unavailable")
        hass.states.async_set(
            "sensor.groupalarm_einsatz",
            "Alarm",
            {"meldung": "Nicht beim Wiederherstellen vorlesen"},
        )
        await hass.async_block_till_done()
        assert enqueue.call_count == 1
        await manager.async_disable()
        hass.states.async_set(
            "sensor.groupalarm_einsatz", "Alarm", {"meldung": "Nach Deaktivierung still"}
        )
        await hass.async_block_till_done()
        assert enqueue.call_count == 1


async def test_cooldown_drops_burst_updates(manager, hass):
    await manager.async_save_profile({**RAW, "automatic": True, "cooldown": 30})
    with patch.object(manager, "_enqueue", return_value="job") as enqueue:
        await manager.async_enable()
        hass.states.async_set("sensor.groupalarm_einsatz", "Alarm", {"meldung": "Erste Meldung"})
        await hass.async_block_till_done()
        hass.states.async_set(
            "sensor.groupalarm_einsatz", "Alarm", {"meldung": "Korrektur direkt danach"}
        )
        await hass.async_block_till_done()
        assert enqueue.call_count == 1


async def test_unauthorized_user_cannot_send_profile(manager, hass):
    p = await manager.async_save_profile(RAW)
    user = SimpleNamespace(
        is_admin=False, permissions=SimpleNamespace(check_entity=lambda entity, policy: False)
    )
    assert not manager.allowed(user, p)
    with patch.object(hass.auth, "async_get_user", return_value=user):
        with pytest.raises(ServiceValidationError, match="Berechtigung"):
            await manager.async_enqueue(p["id"], Context(user_id="unauthorized"), message="Text")


async def test_queue_is_bounded_and_not_replayed_on_disable(manager):
    p = await manager.async_save_profile(RAW)
    await manager.async_enable()
    manager.worker = asyncio.create_task(asyncio.Event().wait())
    for _ in range(10):
        await manager.async_enqueue(p["id"], Context(), message="Test")
    with pytest.raises(ServiceValidationError, match="voll"):
        await manager.async_enqueue(p["id"], Context(), message="Test")
    await manager.async_disable()
    assert manager.queue.empty()
    assert manager.worker is None


async def test_queued_text_is_snapshotted_at_trigger_time(manager, hass):
    p = await manager.async_save_profile(RAW)
    await manager.async_enable()
    manager.worker = asyncio.create_task(asyncio.Event().wait())
    hass.states.async_set(
        "sensor.groupalarm_einsatz", "Alarm", {"meldung": "Ursprüngliche Meldung"}
    )
    await manager.async_enqueue(p["id"], Context(), use_groupalarm=True)
    hass.states.async_set("sensor.groupalarm_einsatz", "Alarm", {"meldung": "Später geändert"})
    assert manager.queue.get_nowait().text == "Achtung: Ursprüngliche Meldung"
    manager.queue.task_done()


async def test_audio_url_expires_and_is_not_publicly_listable(manager):
    view = AnnouncementAudioView(manager)
    manager.audio["unguessable-token"] = (float("inf"), b"RIFFtest")
    response = await view.get(None, "unguessable-token")
    assert response.body == b"RIFFtest"
    assert response.headers["Cache-Control"] == "private, no-store"
    with pytest.raises(web.HTTPNotFound):
        await view.get(None, "wrong-token")
    manager.audio["expired"] = (0, b"old")
    with pytest.raises(web.HTTPNotFound):
        await view.get(None, "expired")


async def test_real_ffmpeg_decodes_and_combines_audio():
    speech, _ = make_wav(b"", bytes(4800))
    pcm = await decode_speech("/usr/bin/ffmpeg", speech)
    assert len(pcm) == 4800
    gong = load_gongs()["doppelgong"]
    wav, duration = make_wav(gong, pcm)
    with wave.open(io.BytesIO(wav)) as stream:
        combined = stream.readframes(stream.getnframes())
    assert combined.startswith(gong)
    assert combined.endswith(pcm)
    assert duration == len(combined) / (RATE * 2)


class FakePiper(tts.TextToSpeechEntity):
    _attr_name = "Test Piper"
    _attr_unique_id = "test-piper"
    _attr_default_language = "de_DE"
    _attr_supported_languages = ["de_DE"]

    async def async_get_tts_audio(self, message, language, options=None):
        return "wav", make_wav(b"", bytes(4800))[0]


async def test_real_tts_audio_to_overlay_service(manager, hass):
    assert await async_setup_component(hass, "tts", {})
    entity = FakePiper()
    await hass.data[tts.DATA_COMPONENT].async_add_entities([entity])
    hass.states.async_set(
        "media_player.sonos",
        "idle",
        {"supported_features": int(Feature.PLAY_MEDIA | Feature.MEDIA_ANNOUNCE)},
    )
    p = clean_profile(
        hass, {**RAW, "tts_entity": entity.entity_id, "audio_base_url": "http://ha.test:8123"}
    )
    p["id"] = "test"
    calls = []

    async def play(call):
        calls.append(call)

    hass.services.async_register("media_player", "play_media", play)
    duration = await manager._play(Job("j1", p, "Dies ist ein Test", Context()))
    assert duration > 1
    payload = calls[0].data
    assert payload["announce"] is True
    assert payload["extra"] == {"volume": 45}
    assert payload["media_content_id"].startswith(
        "http://ha.test:8123/api/dlrg_duelmen/announcement/"
    )
    assert len(manager.audio) == 1
    assert "Dies" not in payload["media_content_id"]


async def test_normal_playback_restores_volume_even_when_playback_fails(manager, hass):
    p = clean_profile(
        hass, {**RAW, "playback_mode": "normal", "audio_base_url": "http://ha.test:8123"}
    )
    p["id"] = "test"

    calls = []

    async def volume(call):
        calls.append(call)

    async def play(call):
        raise HomeAssistantError("speaker error")

    hass.services.async_register("media_player", "volume_set", volume)
    hass.services.async_register("media_player", "play_media", play)
    with pytest.raises(HomeAssistantError):
        await manager._play(Job("j1", p, "", Context(), True))
    assert calls[-1].data["volume_level"] == 0.2


async def test_unavailable_speaker_fails_before_tts_or_playback(manager, hass):
    p = clean_profile(hass, RAW)
    hass.states.async_set("media_player.sonos", "unavailable")
    with patch("homeassistant.components.tts.async_get_media_source_audio") as tts_audio:
        with pytest.raises(HomeAssistantError, match="nicht erreichbar"):
            await manager._play(Job("j1", p, "Test", Context()))
        tts_audio.assert_not_called()


async def test_audio_byte_ranges_support_speaker_probes(manager):
    manager.audio["token"] = (float("inf"), b"0123456789")
    view = AnnouncementAudioView(manager)
    response = await view.get(SimpleNamespace(headers={"Range": "bytes=2-5"}), "token")
    assert response.status == 206
    assert response.body == b"2345"
    assert response.headers["Content-Range"] == "bytes 2-5/10"
    with pytest.raises(web.HTTPRequestRangeNotSatisfiable):
        await view.get(SimpleNamespace(headers={"Range": "bytes=50-100"}), "token")
    assert (await view.head(SimpleNamespace(headers={}), "token")).status == 200


async def test_queue_serializes_multiple_cards_and_does_not_log_speech(manager, caplog):
    p = await manager.async_save_profile(RAW)
    await manager.async_enable()
    played = []

    async def play(job):
        played.append(job.text)
        if job.text == "Private incident payload":
            raise HomeAssistantError("Upstream error includes Private incident payload")
        return None

    with patch.object(manager, "_play", side_effect=play):
        await manager.async_enqueue(p["id"], Context(), message="Private incident payload")
        await manager.async_enqueue(p["id"], Context(), message="Second message")
        await manager.queue.join()
        assert played == ["Private incident payload", "Second message"]
        assert manager.status["state"] == "idle"
        assert "Private incident payload" not in caplog.text


async def test_alarm_id_can_trigger_new_alarm_with_identical_text(manager, hass):
    await manager.async_save_profile(
        {**RAW, "automatic": True, "cooldown": 0, "trigger_attribute": "alarm_id"}
    )
    with patch.object(manager, "_enqueue", return_value="job") as enqueue:
        await manager.async_enable()
        hass.states.async_set(
            "sensor.groupalarm_einsatz", "Alarm", {"meldung": "Wasserrettung", "alarm_id": "eins"}
        )
        await hass.async_block_till_done()
        hass.states.async_set(
            "sensor.groupalarm_einsatz", "Alarm", {"meldung": "Wasserrettung", "alarm_id": "zwei"}
        )
        await hass.async_block_till_done()
        assert enqueue.call_count == 2


async def test_long_speech_is_rejected_instead_of_truncated():
    speech, _ = make_wav(b"", bytes(RATE * 2 * 91))
    with pytest.raises(HomeAssistantError, match="90 Sekunden"):
        await decode_speech("/usr/bin/ffmpeg", speech)


async def test_full_preview_is_browser_only_and_exact_audio_is_reused(manager, hass):
    assert await async_setup_component(hass, "tts", {})
    voice = FakePiper()
    await hass.data[tts.DATA_COMPONENT].async_add_entities([voice])
    p = await manager.async_save_profile(
        {**RAW, "tts_entity": voice.entity_id, "audio_base_url": "http://ha.test:8123"}
    )
    await manager.async_enable()
    hass.states.async_set("media_player.sonos", "unavailable")
    hass.states.async_set(
        "sensor.groupalarm_einsatz", "Alarm", {"meldung": "Vorher geprüfter Text"}
    )
    calls = []

    async def play(call):
        calls.append(call)

    hass.services.async_register("media_player", "play_media", play)
    with patch.object(manager, "_prepare_audio", wraps=manager._prepare_audio) as prepare:
        preview = await manager.async_preview(p["id"], Context(), use_groupalarm=True)
        assert preview["text"] == "Achtung: Vorher geprüfter Text"
        assert calls == []
        data = manager.audio[preview["preview_id"]][1]
        assert data.startswith(b"RIFF")
        # The source changes after listening, but explicit sending of the
        # preview must use the exact checked content and bytes.
        hass.states.async_set("sensor.groupalarm_einsatz", "Alarm", {"meldung": "Später geändert"})
        hass.states.async_set(
            "media_player.sonos",
            "idle",
            {"supported_features": int(Feature.PLAY_MEDIA | Feature.MEDIA_ANNOUNCE)},
        )
        manager.worker = asyncio.create_task(asyncio.Event().wait())
        await manager.async_enqueue(
            p["id"], Context(), use_groupalarm=True, preview_id=preview["preview_id"]
        )
        job = manager.queue.get_nowait()
        manager.queue.task_done()
        assert job.text == "Achtung: Vorher geprüfter Text"
        await manager._play(job)
        assert len(calls) == 1
        assert preview["preview_id"] in calls[0].data["media_content_id"]
        assert prepare.call_count == 1
        assert manager.audio[preview["preview_id"]][1] == data
        with pytest.raises(ServiceValidationError, match="geändert"):
            await manager.async_enqueue(
                p["id"],
                Context(),
                message="Anderer Text",
                use_groupalarm=True,
                preview_id=preview["preview_id"],
            )
        manager._drop_audio(preview["preview_id"])
        with pytest.raises(ServiceValidationError, match="abgelaufen"):
            await manager.async_enqueue(
                p["id"], Context(), use_groupalarm=True, preview_id=preview["preview_id"]
            )
