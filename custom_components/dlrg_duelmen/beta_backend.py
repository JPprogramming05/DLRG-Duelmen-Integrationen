"""Optional Rust evaluator; v0.3.2 config entries and archives stay compatible."""

from __future__ import annotations

import json
import logging
from time import monotonic
from urllib.parse import urlsplit

import voluptuous as vol
from aiohttp import ClientError, ClientTimeout
from homeassistant.components import websocket_api
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store

DATA = "dlrg_duelmen_beta_backend"
PROTOCOL = 1
MAX_BYTES = 16 * 1024 * 1024
_LOGGER = logging.getLogger(__name__)


def normalized_url(value):
    parts = urlsplit(str(value).strip())
    if (
        parts.scheme not in {"http", "https"}
        or not parts.hostname
        or parts.username
        or parts.password
        or parts.path not in {"", "/"}
        or parts.query
        or parts.fragment
    ):
        raise ValueError("Nur die HTTP(S)-Adresse des lokalen Dienstes angeben")
    try:
        parts.port
    except ValueError:
        raise ValueError("Ungültiger Port") from None
    return parts.geturl().rstrip("/")


class BetaBackend:
    def __init__(self, hass):
        self.hass = hass
        self.store = Store(hass, 1, DATA, private=True, atomic_writes=True)
        self.config = {"enabled": False, "url": "", "token": ""}
        self.connected = False
        self.failures = 0
        self.last_error = None
        self.retry_after = 0
        self.version = None

    @property
    def engine(self):
        if not self.config["enabled"]:
            return "python"
        return "rust" if self.connected else "python_fallback"

    async def load(self):
        stored = await self.store.async_load()
        if stored is not None:
            if not isinstance(stored, dict) or not isinstance(stored.get("enabled"), bool):
                raise ValueError("Ungültige Beta-Konfiguration; wird nicht überschrieben")
            self.config = {**self.config, **stored}

    def status(self, admin=False):
        result = {
            "label": "Beta 0.4",
            "enabled": self.config["enabled"],
            "connected": self.connected,
            "engine": self.engine,
            "fallback_count": self.failures,
            "last_error": self.last_error,
            "protocol": PROTOCOL,
            "version": self.version,
        }
        if admin:
            result.update(url=self.config["url"], has_token=bool(self.config["token"]))
        return result

    async def _request(self, operation, payload, config):
        async with async_get_clientsession(self.hass).post(
            config["url"] + "/v1/evaluate",
            headers={"Authorization": "Bearer " + config["token"]},
            json={"protocol": PROTOCOL, "operation": operation, "payload": payload},
            timeout=ClientTimeout(total=2),
            allow_redirects=False,
        ) as response:
            if response.status != 200:
                raise ValueError(f"http_{response.status}")
            body = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                body.extend(chunk)
                if len(body) > MAX_BYTES:
                    raise ValueError("response_too_large")
        data = json.loads(body)
        if not isinstance(data, dict) or data.get("protocol") != PROTOCOL:
            raise ValueError("protocol_mismatch")
        result = data.get("result")
        if not isinstance(result, dict):
            raise ValueError("invalid_result")
        validate_result(operation, payload, result)
        self.version = data.get("version")
        return result

    async def request(self, operation, payload):
        if not self.config["enabled"] or monotonic() < self.retry_after:
            return None
        try:
            result = await self._request(operation, payload, dict(self.config))
        except (
            ClientError,
            OSError,
            TimeoutError,
            ValueError,
            KeyError,
            TypeError,
            AttributeError,
        ):
            self.failures += 1
            if self.connected or self.last_error is None:
                _LOGGER.warning(
                    "Rust-Dienst nicht verfügbar oder inkompatibel; Python-Verarbeitung aktiv"
                )
            self.connected = False
            self.last_error = "Dienst nicht erreichbar oder Antwort ungültig"
            self.retry_after = monotonic() + 15
            return None
        self.connected = True
        self.last_error = None
        self.retry_after = 0
        return result

    async def configure(self, settings):
        config = {**self.config, **settings}
        if config["enabled"]:
            config["url"] = normalized_url(config["url"])
            token = config["token"]
            if (
                not isinstance(token, str)
                or not token.isascii()
                or len(token) < 32
                or any(c.isspace() for c in token)
            ):
                raise ValueError("Schlüssel mit mindestens 32 ASCII-Zeichen erforderlich")
            await self._request(
                "alarms",
                {
                    "incidents": [],
                    "source_status": {},
                    "previous": [],
                    "unprimed": [],
                    "started": False,
                },
                config,
            )
        # Save first: a disk error must not silently activate an unsaved configuration.
        await self.store.async_save(config)
        self.config = config
        self.connected = bool(config["enabled"])
        self.retry_after = 0
        self.last_error = None


def validate_result(operation, payload, result):
    """Reject incompatible replies before replacing HA state or an archive."""
    if operation == "alarms":
        data = result.get("data", {})
        if (
            not isinstance(data, dict)
            or not isinstance(data.get("incidents"), list)
            or data.get("source_status") != payload["source_status"]
            or not isinstance(data.get("all_available"), bool)
            or data.get("status") not in {"idle", "active", "partial", "unavailable"}
            or data.get("alarm_display") is not True
            or not isinstance(result.get("events"), list)
        ):
            raise ValueError("invalid_alarms")
        incoming = {item["id"]: item for item in payload["incidents"]}
        if {item["id"]: item for item in data["incidents"]} != incoming:
            raise ValueError("changed_incidents")
        for event in result["events"]:
            if not isinstance(event, dict) or event.get("type") not in {
                "alarm_received",
                "alarm_updated",
                "alarm_active",
                "alarms_cleared",
            }:
                raise ValueError("invalid_event")
            if event["type"] == "alarms_cleared":
                if data["incidents"] or not data["all_available"]:
                    raise ValueError("invalid_clear")
            elif event.get("incident") not in data["incidents"]:
                raise ValueError("invalid_incident")
    elif operation in {"statistics", "report"}:
        archive = result.get("archive", {})
        report = result.get("report", {})
        original = payload["archive"]
        if (
            not isinstance(archive, dict)
            or not isinstance(archive.get("records"), dict)
            or archive.get("bindings") != original["bindings"]
            or archive.get("created_at") != original["created_at"]
            or not original["records"].keys() <= archive["records"].keys()
            or not isinstance(result.get("changed"), bool)
            or not isinstance(result.get("invalid_ids"), list)
            or not isinstance(report, dict)
            or report.get("year") != payload["year"]
            or report.get("profile_entry_id") != payload["entry_id"]
            or any(
                not isinstance(report.get(key), int) or report[key] < 0
                for key in ("total", "today", "month", "excluded_probes")
            )
            or any(
                not isinstance(report.get(key), list) or len(report[key]) != size
                for key, size in (("months", 12), ("weekdays", 7), ("hours", 24))
            )
        ):
            raise ValueError("invalid_statistics")
        mutable_ids = {item["id"] for item in payload.get("items", [])}
        for key, record in archive["records"].items():
            if (
                not isinstance(record, dict)
                or set(record) != {"at", "provider", "source_key", "probe_terms", "category"}
                or not all(
                    isinstance(record[field], str)
                    for field in ("at", "provider", "source_key", "category")
                )
                or not isinstance(record["probe_terms"], list)
                or not all(isinstance(term, str) for term in record["probe_terms"])
                or record["provider"] not in {"groupalarm", "divera"}
            ):
                raise ValueError("invalid_record")
            if (
                key in original["records"]
                and key not in mutable_ids
                and record != original["records"][key]
            ):
                raise ValueError("changed_archive")
    elif operation == "export" and not isinstance(result.get("content"), str):
        raise ValueError("invalid_export")


def backend(hass):
    return hass.data.get(DATA)


async def evaluate(hass, operation, payload):
    client = backend(hass)
    return await client.request(operation, payload) if client is not None else None


def engine(hass):
    client = backend(hass)
    return client.engine if client is not None else "python"


async def async_setup_beta_backend(hass):
    if DATA in hass.data:
        return
    client = BetaBackend(hass)
    await client.load()
    hass.data[DATA] = client
    for handler in (websocket_status, websocket_configure):
        websocket_api.async_register_command(hass, handler)


@websocket_api.websocket_command({vol.Required("type"): "dlrg_duelmen/beta/status"})
@websocket_api.async_response
async def websocket_status(hass, connection, msg):
    connection.send_result(msg["id"], backend(hass).status(connection.user.is_admin))


@websocket_api.websocket_command(
    {
        vol.Required("type"): "dlrg_duelmen/beta/configure",
        vol.Required("enabled"): bool,
        vol.Optional("url"): str,
        vol.Optional("token"): str,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_configure(hass, connection, msg):
    settings = {key: msg[key] for key in ("enabled", "url", "token") if key in msg}
    try:
        await backend(hass).configure(settings)
    except (ClientError, OSError, TimeoutError, ValueError, KeyError, TypeError):
        connection.send_error(
            msg["id"], "backend_unavailable", "Adresse, Schlüssel und gestartete Rust-App prüfen"
        )
        return
    # All coordinators use the new mode on their next regular refresh. No entry reload needed.
    connection.send_result(msg["id"], backend(hass).status(True))
