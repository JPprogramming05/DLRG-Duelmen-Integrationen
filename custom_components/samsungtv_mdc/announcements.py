"""Persistent announcement profiles, GroupAlarm routing and bounded audio playback."""

from __future__ import annotations

import asyncio
import json
import logging
import math
import re
import secrets
import string
import time
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

import voluptuous as vol
from aiohttp import web
from homeassistant.auth.permissions.const import POLICY_CONTROL, POLICY_READ
from homeassistant.components import frontend, websocket_api
from homeassistant.components.http import HomeAssistantView, StaticPathConfig
from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import Context, HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_state_change_event
from homeassistant.helpers.network import get_url
from homeassistant.helpers.storage import Store

from .announcement_audio import GONG_IDS, AnnouncementError, decode_speech, load_gongs, make_wav
from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
DATA_KEY = f"{DOMAIN}_announcements"
ASSET_URL = "/dlrg_duelmen/assets"
ASSETS = Path(__file__).parent / "assets"
MAX_TEXT = 1500
INACTIVE = {
    "",
    "off",
    "unknown",
    "unavailable",
    "none",
    "idle",
    "0",
    "kein einsatz",
    "keine einsätze",
}
PROFILE_SCHEMA = vol.Schema(
    {
        vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=80)),
        vol.Required("speakers"): vol.All([cv.entity_id], vol.Length(min=1, max=12)),
        vol.Required("tts_entity"): cv.entity_id,
        vol.Optional("text", default="Achtung, eine Durchsage."): vol.All(
            cv.string, vol.Length(min=1, max=MAX_TEXT)
        ),
        vol.Optional("gong", default="doppelgong"): vol.In(("none", *GONG_IDS)),
        vol.Optional("volume", default=0.45): vol.All(vol.Coerce(float), vol.Range(min=0, max=1)),
        vol.Optional("playback_mode", default="announce"): vol.In(("announce", "normal")),
        vol.Optional("language", default=""): vol.All(cv.string, vol.Length(max=40)),
        vol.Optional("audio_base_url", default=""): cv.string,
        vol.Optional("groupalarm_entity", default=""): cv.string,
        vol.Optional("message_attribute", default=""): cv.string,
        vol.Optional("trigger_attribute", default=""): cv.string,
        vol.Optional("automatic", default=False): cv.boolean,
        vol.Optional("cooldown", default=15): vol.All(vol.Coerce(int), vol.Range(min=0, max=3600)),
    }
)


def clean_profile(hass: HomeAssistant, data: dict) -> dict:
    try:
        profile = PROFILE_SCHEMA(data)
    except vol.Invalid as err:
        raise ServiceValidationError(f"Ungültiges Ansageprofil: {err}") from err
    if not math.isfinite(profile["volume"]):
        raise ServiceValidationError("Die Lautstärke muss eine endliche Zahl sein.")
    profile["name"] = profile["name"].strip()
    profile["text"] = profile["text"].strip()
    if not profile["name"] or not profile["text"]:
        raise ServiceValidationError("Name und Text dürfen nicht leer sein.")
    profile["speakers"] = list(dict.fromkeys(profile["speakers"]))
    for entity in profile["speakers"]:
        if not entity.startswith("media_player.") or hass.states.get(entity) is None:
            raise ServiceValidationError("Bitte vorhandene Lautsprecher auswählen.")
    if (
        not profile["tts_entity"].startswith("tts.")
        or hass.states.get(profile["tts_entity"]) is None
    ):
        raise ServiceValidationError("Bitte eine eingerichtete TTS-Stimme auswählen, z. B. Piper.")
    source = profile["groupalarm_entity"].strip()
    profile["groupalarm_entity"] = source
    if source and hass.states.get(source) is None:
        raise ServiceValidationError("Die GroupAlarm-Quellentität wurde nicht gefunden.")
    if profile["automatic"] and not source:
        raise ServiceValidationError("Für automatische Ansagen eine GroupAlarm-Quelle auswählen.")
    base = profile["audio_base_url"].strip().rstrip("/")
    if base:
        parsed = urlsplit(base)
        if (
            parsed.scheme not in ("http", "https")
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.query
            or parsed.fragment
            or parsed.path not in ("", "/")
        ):
            raise ServiceValidationError(
                "Die Audio-Basis-URL muss die Home-Assistant-Adresse ohne Pfad oder Zugangsdaten sein."
            )
    profile["audio_base_url"] = base
    return profile


def source_value(state, attribute: str) -> str:
    if state is None:
        return ""
    value = state.attributes.get(attribute) if attribute else state.state
    if value is None:
        return ""
    return (
        json.dumps(value, ensure_ascii=False, sort_keys=True)
        if isinstance(value, (dict, list))
        else str(value).strip()
    )


def render_message(
    profile: dict, state, message: str | None = None, use_groupalarm: bool = False
) -> str:
    text = profile["text"] if message is None else message.strip()
    if use_groupalarm:
        if state is None or state.state in ("unknown", "unavailable"):
            raise ServiceValidationError("Die GroupAlarm-Quelle ist nicht erreichbar.")
        value = source_value(state, profile["message_attribute"])
        if value.casefold() in INACTIVE:
            raise ServiceValidationError("Es liegt keine vorlesbare GroupAlarm-Meldung vor.")
        values = {
            key: str(value)
            for key, value in state.attributes.items()
            if re.fullmatch(r"[A-Za-z_]\w*", key)
        }
        values.update(meldung=value, zustand=state.state, quelle=state.entity_id)
        try:
            for _literal, field, spec, conversion in string.Formatter().parse(text):
                if field is not None and (
                    not re.fullmatch(r"[A-Za-z_]\w*", field) or spec or conversion
                ):
                    raise ValueError("Nur einfache Platzhalter sind erlaubt")
            text = text.format_map(values)
        except (ValueError, KeyError) as err:
            raise ServiceValidationError(
                "Text enthält einen unbekannten Platzhalter. Verfügbar: {meldung}, {zustand}, {quelle} und Attribute der Quellentität."
            ) from err
    if not text.strip() or len(text) > MAX_TEXT:
        raise ServiceValidationError(f"Der Ansagetext muss 1 bis {MAX_TEXT} Zeichen enthalten.")
    return text


@dataclass
class Job:
    id: str
    profile: dict
    text: str
    context: Context
    gong_only: bool = False
    preview_id: str | None = None


class AnnouncementManager:
    def __init__(self, hass: HomeAssistant):
        self.hass = hass
        self.store = Store(hass, 1, "dlrg_duelmen.announcements")
        self.profiles: dict[str, dict] = {}
        self.enabled = False
        self.queue: asyncio.Queue[Job] = asyncio.Queue(maxsize=10)
        self.worker: asyncio.Task | None = None
        self.gongs: dict[str, bytes] = {}
        self.audio: OrderedDict[str, tuple[float, bytes]] = OrderedDict()
        self.expiry_handles = {}
        self.previews = {}
        self.preview_lock = asyncio.Lock()
        self.listeners = set()
        self.unsub_state = None
        self.lock = asyncio.Lock()
        self.last_auto: dict[str, float] = {}
        self.status = {"state": "idle", "profile": "", "error": "", "job_id": ""}

    async def async_initialize(self):
        saved = await self.store.async_load()
        self.profiles = saved.get("profiles", {}) if saved else {}
        self.gongs = await self.hass.async_add_executor_job(load_gongs)

    @callback
    def snapshot(self, user=None):
        profiles = [
            dict(p) for p in self.profiles.values() if user is None or self.allowed(user, p)
        ]
        return {
            "enabled": self.enabled,
            "profiles": profiles,
            "status": dict(self.status),
            "queued": self.queue.qsize(),
        }

    @staticmethod
    def allowed(user, profile, read_source=True):
        if user.is_admin:
            return True
        if not all(
            user.permissions.check_entity(entity, POLICY_CONTROL) for entity in profile["speakers"]
        ):
            return False
        source = profile["groupalarm_entity"]
        return not read_source or not source or user.permissions.check_entity(source, POLICY_READ)

    @callback
    def notify(self):
        for listener in tuple(self.listeners):
            listener()

    async def async_enable(self):
        self.enabled = True
        self._listen()
        self.notify()

    async def async_disable(self):
        self.enabled = False
        if self.unsub_state:
            self.unsub_state()
            self.unsub_state = None
        if self.worker:
            self.worker.cancel()
            try:
                await self.worker
            except asyncio.CancelledError:
                pass
            self.worker = None
        while not self.queue.empty():
            self.queue.get_nowait()
            self.queue.task_done()
        self.audio.clear()
        self.previews.clear()
        for handle in self.expiry_handles.values():
            handle.cancel()
        self.expiry_handles.clear()
        self.status = {"state": "idle", "profile": "", "error": "", "job_id": ""}
        self.notify()

    async def async_save_profile(self, data, profile_id=None, expected_revision=None):
        profile = clean_profile(self.hass, data)
        async with self.lock:
            if profile_id:
                old = self.profiles.get(profile_id)
                if old is None or old["revision"] != expected_revision:
                    raise ServiceValidationError(
                        "Das Profil wurde inzwischen geändert. Bitte neu öffnen."
                    )
            elif len(self.profiles) >= 50:
                raise ServiceValidationError(
                    "Es können höchstens 50 Ansageprofile gespeichert werden."
                )
            profile_id = profile_id or uuid4().hex
            profile.update(
                id=profile_id, revision=self.profiles.get(profile_id, {}).get("revision", 0) + 1
            )
            updated = {**self.profiles, profile_id: profile}
            await self.store.async_save({"profiles": updated})
            self.profiles = updated
        self._listen()
        self.notify()
        return profile

    async def async_delete_profile(self, profile_id, revision):
        async with self.lock:
            old = self.profiles.get(profile_id)
            if old is None or old["revision"] != revision:
                raise ServiceValidationError(
                    "Das Profil wurde inzwischen geändert. Bitte neu öffnen."
                )
            updated = dict(self.profiles)
            del updated[profile_id]
            await self.store.async_save({"profiles": updated})
            self.profiles = updated
        self._listen()
        self.notify()

    @callback
    def _listen(self):
        if self.unsub_state:
            self.unsub_state()
            self.unsub_state = None
        sources = {
            p["groupalarm_entity"]
            for p in self.profiles.values()
            if p["automatic"] and p["groupalarm_entity"]
        }
        if self.enabled and sources:
            self.unsub_state = async_track_state_change_event(
                self.hass, sources, self._state_changed
            )

    @callback
    def _state_changed(self, event):
        old, new = event.data.get("old_state"), event.data.get("new_state")
        # Never replay a retained alarm on boot or recovery from unavailable.
        if (
            old is None
            or new is None
            or old.state in ("unknown", "unavailable")
            or new.state in ("unknown", "unavailable")
        ):
            return
        for profile in tuple(self.profiles.values()):
            if not profile["automatic"] or profile["groupalarm_entity"] != new.entity_id:
                continue
            trigger = profile.get("trigger_attribute") or profile["message_attribute"]
            before = source_value(old, trigger)
            trigger_value = source_value(new, trigger)
            value = source_value(new, profile["message_attribute"])
            if trigger_value == before or not trigger_value or value.casefold() in INACTIVE:
                continue
            now = time.monotonic()
            if now - self.last_auto.get(profile["id"], -3601) < profile["cooldown"]:
                continue
            try:
                text = render_message(profile, new, use_groupalarm=True)
                self._enqueue(profile, text, event.context)
                self.last_auto[profile["id"]] = now
            except HomeAssistantError as err:
                self.status.update(state="error", error=str(err), profile=profile["name"])
                self.notify()
                _LOGGER.warning(
                    "Eine automatische DLRG-Durchsage konnte nicht eingereiht werden: %s", err
                )

    async def _profile_for_context(self, profile_id, context):
        profile = self.profiles.get(profile_id)
        if profile is None:
            raise ServiceValidationError("Ansageprofil nicht gefunden.")
        if context.user_id:
            user = await self.hass.auth.async_get_user(context.user_id)
            if user is None or not self.allowed(user, profile):
                raise ServiceValidationError("Keine Berechtigung für dieses Ansageprofil.")
        return profile

    async def async_preview(self, profile_id, context, message=None, use_groupalarm=False):
        profile = await self._profile_for_context(profile_id, context)
        if not self.enabled:
            raise ServiceValidationError("Bitte zuerst die Durchsagen aktivieren.")
        if self.preview_lock.locked():
            raise ServiceValidationError(
                "Es wird bereits eine Vorhörfassung erstellt. Bitte gleich erneut versuchen."
            )
        state = (
            self.hass.states.get(profile["groupalarm_entity"])
            if profile["groupalarm_entity"]
            else None
        )
        text = render_message(profile, state, message, use_groupalarm)
        async with self.preview_lock:
            token, duration = await self._prepare_audio(profile, text)
        self.previews[token] = {
            "profile_id": profile_id,
            "revision": profile["revision"],
            "user_id": context.user_id,
            "message": message,
            "use_groupalarm": use_groupalarm,
            "text": text,
            "duration": duration,
        }
        return {
            "preview_id": token,
            "url": f"/api/dlrg_duelmen/announcement/{token}.wav",
            "text": text,
            "duration": duration,
        }

    async def async_enqueue(
        self,
        profile_id,
        context,
        message=None,
        use_groupalarm=False,
        gong_only=False,
        preview_id=None,
    ):
        profile = await self._profile_for_context(profile_id, context)
        if preview_id:
            preview = self.previews.get(preview_id)
            item = self.audio.get(preview_id)
            if preview is None or item is None or item[0] <= time.monotonic():
                raise ServiceValidationError(
                    "Die Vorhörfassung ist abgelaufen. Bitte erneut vorhören."
                )
            if (
                preview["profile_id"] != profile_id
                or preview["revision"] != profile["revision"]
                or preview["user_id"] != context.user_id
                or preview["message"] != message
                or preview["use_groupalarm"] != use_groupalarm
                or gong_only
            ):
                raise ServiceValidationError(
                    "Das Profil oder der Text wurde geändert. Bitte erneut vorhören."
                )
            text = preview["text"]
        else:
            state = (
                self.hass.states.get(profile["groupalarm_entity"])
                if profile["groupalarm_entity"]
                else None
            )
            text = "" if gong_only else render_message(profile, state, message, use_groupalarm)
        if gong_only and profile["gong"] == "none":
            raise ServiceValidationError("Für dieses Profil ist kein Gong ausgewählt.")
        return self._enqueue(profile, text, context, gong_only, preview_id)

    @callback
    def _enqueue(self, profile, text, context, gong_only=False, preview_id=None):
        if not self.enabled:
            raise ServiceValidationError(
                "Bitte zuerst DLRG Dülmen Integration → Durchsagen einrichten."
            )
        if self.queue.full():
            raise ServiceValidationError(
                "Die Ansagewarteschlange ist voll. Bitte später erneut versuchen."
            )
        job = Job(uuid4().hex, dict(profile), text, context, gong_only, preview_id)
        self.queue.put_nowait(job)
        if self.worker is None or self.worker.done():
            self.worker = self.hass.async_create_background_task(
                self._run(), "DLRG announcement queue"
            )
        self.notify()
        return job.id

    async def _run(self):
        while not self.queue.empty():
            job = self.queue.get_nowait()
            self.status.update(
                state="preparing", profile=job.profile["name"], error="", job_id=job.id
            )
            self.notify()
            try:
                duration = await self._play(job)
                if duration is not None:
                    self.status.update(state="playing")
                    self.notify()
                    await asyncio.sleep(duration + 0.5)
                self.status.update(state="idle")
            except asyncio.CancelledError:
                raise
            except Exception as err:
                # No message content, media URL or incident data in logs.
                self.status.update(
                    state="error",
                    error=str(err)
                    if isinstance(err, AnnouncementError)
                    else "Die Ansage ist fehlgeschlagen. TTS, Lautsprecher und Audio-URL prüfen.",
                )
                _LOGGER.warning("DLRG-Durchsage fehlgeschlagen (%s)", type(err).__name__)
            finally:
                self.queue.task_done()
                self.notify()

    @callback
    def _drop_audio(self, token):
        self.audio.pop(token, None)
        self.previews.pop(token, None)
        if handle := self.expiry_handles.pop(token, None):
            handle.cancel()

    async def _prepare_audio(self, p, text, gong_only=False):
        from homeassistant.components import tts
        from homeassistant.components.ffmpeg import get_ffmpeg_manager
        from homeassistant.components.tts.media_source import generate_media_source_id

        speech = b""
        if not gong_only:
            if self.hass.states.get(p["tts_entity"]) is None:
                raise AnnouncementError("Die ausgewählte TTS-Stimme ist nicht mehr vorhanden.")
            async with asyncio.timeout(60):
                source = generate_media_source_id(
                    self.hass,
                    text,
                    engine=p["tts_entity"],
                    language=p["language"] or None,
                    cache=False,
                )
                _extension, audio = await tts.async_get_media_source_audio(self.hass, source)
                speech = await decode_speech(get_ffmpeg_manager(self.hass).binary, audio)
        wav, duration = await self.hass.async_add_executor_job(
            make_wav, self.gongs[p["gong"]], speech
        )
        token = secrets.token_urlsafe(32)
        now = time.monotonic()
        for key in list(self.audio):
            if self.audio[key][0] <= now:
                self._drop_audio(key)
        while self.audio and (
            len(self.audio) >= 12
            or sum(len(value[1]) for value in self.audio.values()) + len(wav) > 32 * 1024 * 1024
        ):
            oldest = next(iter(self.audio))
            self._drop_audio(oldest)
        self.audio[token] = (now + 300, wav)
        self.expiry_handles[token] = self.hass.loop.call_later(300, self._drop_audio, token)
        return token, duration

    async def _play(self, job: Job):
        p = job.profile
        for entity in p["speakers"]:
            state = self.hass.states.get(entity)
            if state is None or state.state in ("unknown", "unavailable"):
                raise AnnouncementError("Ein ausgewählter Lautsprecher ist nicht erreichbar.")
            features = int(state.attributes.get("supported_features", 0))
            if not features & MediaPlayerEntityFeature.PLAY_MEDIA:
                raise AnnouncementError(
                    "Ein ausgewählter Lautsprecher unterstützt keine Medienwiedergabe."
                )
            if (
                p["playback_mode"] == "announce"
                and not features & MediaPlayerEntityFeature.MEDIA_ANNOUNCE
            ):
                raise AnnouncementError(
                    "Ein Lautsprecher unterstützt keine Overlay-Ansagen. Im Profil normale Wiedergabe auswählen."
                )
            if (
                p["playback_mode"] == "normal"
                and not features & MediaPlayerEntityFeature.VOLUME_SET
            ):
                raise AnnouncementError(
                    "Für normale Wiedergabe wird eine regelbare Lautstärke benötigt."
                )
        if job.preview_id:
            preview = self.previews.get(job.preview_id)
            item = self.audio.get(job.preview_id)
            if preview is None or item is None or item[0] <= time.monotonic():
                raise AnnouncementError(
                    "Die Vorhörfassung ist vor der Ausgabe abgelaufen. Bitte erneut vorhören."
                )
            token, duration = job.preview_id, preview["duration"]
        else:
            token, duration = await self._prepare_audio(p, job.text, job.gong_only)
        try:
            base = p["audio_base_url"] or get_url(self.hass, prefer_external=False)
        except HomeAssistantError as err:
            raise AnnouncementError(
                "Home-Assistant-Adresse nicht ermittelbar. Im Profil die Audio-Basis-URL eintragen."
            ) from err
        url = f"{base.rstrip('/')}/api/dlrg_duelmen/announcement/{token}.wav"
        payload = {
            "entity_id": p["speakers"],
            "media_content_id": url,
            "media_content_type": "audio/wav",
        }
        if p["playback_mode"] == "announce":
            payload.update(announce=True, extra={"volume": round(p["volume"] * 100)})
            await self.hass.services.async_call(
                "media_player", "play_media", payload, blocking=True, context=job.context
            )
        else:
            volumes = {
                entity: self.hass.states.get(entity).attributes.get("volume_level")
                for entity in p["speakers"]
            }
            try:
                await self.hass.services.async_call(
                    "media_player",
                    "volume_set",
                    {"entity_id": p["speakers"], "volume_level": p["volume"]},
                    blocking=True,
                    context=job.context,
                )
                await self.hass.services.async_call(
                    "media_player", "play_media", payload, blocking=True, context=job.context
                )
                self.status.update(state="playing")
                self.notify()
                await asyncio.sleep(duration + 0.5)
            finally:
                for entity, volume in volumes.items():
                    if volume is not None:
                        try:
                            await self.hass.services.async_call(
                                "media_player",
                                "volume_set",
                                {"entity_id": entity, "volume_level": volume},
                                blocking=True,
                                context=job.context,
                            )
                        except HomeAssistantError:
                            _LOGGER.warning(
                                "Lautstärke nach DLRG-Durchsage nicht wiederhergestellt"
                            )
            return None
        return duration


class AnnouncementAudioView(HomeAssistantView):
    url = "/api/dlrg_duelmen/announcement/{token}.wav"
    name = "api:dlrg_duelmen:announcement"
    requires_auth = False

    def __init__(self, manager):
        self.manager = manager

    async def get(self, request, token):
        item = self.manager.audio.get(token)
        if item is None or item[0] <= time.monotonic():
            self.manager._drop_audio(token)
            raise web.HTTPNotFound()
        data = item[1]
        headers = {
            "Cache-Control": "private, no-store",
            "Referrer-Policy": "no-referrer",
            "Accept-Ranges": "bytes",
        }
        range_header = request.headers.get("Range", "") if request is not None else ""
        status = 200
        if range_header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", range_header)
            if match is None or not any(match.groups()):
                raise web.HTTPRequestRangeNotSatisfiable(
                    headers={"Content-Range": f"bytes */{len(data)}"}
                )
            start_text, end_text = match.groups()
            if start_text:
                start = int(start_text)
                end = min(int(end_text), len(data) - 1) if end_text else len(data) - 1
            else:
                start, end = max(0, len(data) - int(end_text)), len(data) - 1
            if start > end or start >= len(data):
                raise web.HTTPRequestRangeNotSatisfiable(
                    headers={"Content-Range": f"bytes */{len(data)}"}
                )
            headers["Content-Range"] = f"bytes {start}-{end}/{len(data)}"
            data = data[start : end + 1]
            status = 206
        return web.Response(body=data, status=status, content_type="audio/wav", headers=headers)

    async def head(self, request, token):
        return await self.get(request, token)


async def async_setup_announcements(hass: HomeAssistant):
    if DATA_KEY in hass.data:
        return hass.data[DATA_KEY]
    manager = AnnouncementManager(hass)
    await manager.async_initialize()
    hass.data[DATA_KEY] = manager
    await hass.http.async_register_static_paths(
        [StaticPathConfig(ASSET_URL, str(ASSETS), cache_headers=True)]
    )
    hass.http.register_view(AnnouncementAudioView(manager))
    version = json.loads(
        await hass.async_add_executor_job((Path(__file__).parent / "manifest.json").read_text)
    )["version"]
    frontend.add_extra_js_url(hass, f"{ASSET_URL}/dlrg-announcement-card.js?v={version}")
    for command in (ws_get, ws_subscribe, ws_save, ws_delete, ws_send, ws_preview):
        websocket_api.async_register_command(hass, command)

    async def announce(call: ServiceCall):
        await manager.async_enqueue(
            call.data["profile_id"],
            call.context,
            call.data.get("message"),
            call.data.get("use_groupalarm", False),
        )

    hass.services.async_register(
        DOMAIN,
        "announce",
        announce,
        vol.Schema(
            {
                vol.Required("profile_id"): cv.string,
                vol.Optional("message"): cv.string,
                vol.Optional("use_groupalarm", default=False): cv.boolean,
            }
        ),
    )

    async def stop_announcements(event):
        await manager.async_disable()

    hass.bus.async_listen_once("homeassistant_stop", stop_announcements)
    return manager


@websocket_api.websocket_command({vol.Required("type"): "dlrg_duelmen/announcements/get"})
@websocket_api.async_response
async def ws_get(hass, connection, msg):
    connection.send_result(msg["id"], hass.data[DATA_KEY].snapshot(connection.user))


@websocket_api.websocket_command({vol.Required("type"): "dlrg_duelmen/announcements/subscribe"})
@websocket_api.async_response
async def ws_subscribe(hass, connection, msg):
    manager = hass.data[DATA_KEY]

    def push():
        connection.send_event(msg["id"], manager.snapshot(connection.user))

    manager.listeners.add(push)
    connection.subscriptions[msg["id"]] = lambda: manager.listeners.discard(push)
    connection.send_result(msg["id"])
    push()


@websocket_api.websocket_command(
    {
        vol.Required("type"): "dlrg_duelmen/announcements/save",
        vol.Required("profile"): dict,
        vol.Optional("profile_id"): str,
        vol.Optional("expected_revision"): int,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_save(hass, connection, msg):
    try:
        p = await hass.data[DATA_KEY].async_save_profile(
            msg["profile"], msg.get("profile_id"), msg.get("expected_revision")
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "invalid_profile", str(err))
    else:
        connection.send_result(msg["id"], p)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "dlrg_duelmen/announcements/delete",
        vol.Required("profile_id"): str,
        vol.Required("expected_revision"): int,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_delete(hass, connection, msg):
    try:
        await hass.data[DATA_KEY].async_delete_profile(msg["profile_id"], msg["expected_revision"])
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "invalid_profile", str(err))
    else:
        connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): "dlrg_duelmen/announcements/send",
        vol.Required("profile_id"): str,
        vol.Optional("message"): str,
        vol.Optional("use_groupalarm", default=False): bool,
        vol.Optional("gong_only", default=False): bool,
        vol.Optional("preview_id"): str,
    }
)
@websocket_api.async_response
async def ws_send(hass, connection, msg):
    try:
        job = await hass.data[DATA_KEY].async_enqueue(
            msg["profile_id"],
            connection.context(msg),
            msg.get("message"),
            msg["use_groupalarm"],
            msg["gong_only"],
            msg.get("preview_id"),
        )
    except HomeAssistantError as err:
        connection.send_error(msg["id"], "cannot_announce", str(err))
    else:
        connection.send_result(msg["id"], {"job_id": job})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "dlrg_duelmen/announcements/preview",
        vol.Required("profile_id"): str,
        vol.Optional("message"): str,
        vol.Optional("use_groupalarm", default=False): bool,
    }
)
@websocket_api.async_response
async def ws_preview(hass, connection, msg):
    try:
        result = await hass.data[DATA_KEY].async_preview(
            msg["profile_id"], connection.context(msg), msg.get("message"), msg["use_groupalarm"]
        )
    except (ServiceValidationError, AnnouncementError) as err:
        connection.send_error(msg["id"], "cannot_preview", str(err))
    except Exception:
        connection.send_error(
            msg["id"],
            "cannot_preview",
            "Die Vorhörfassung konnte nicht erstellt werden. TTS-Stimme und Text prüfen.",
        )
    else:
        connection.send_result(msg["id"], result)
