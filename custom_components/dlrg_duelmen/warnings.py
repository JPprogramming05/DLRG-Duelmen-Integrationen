"""BBK/NINA warning retrieval, filtering and edge-triggered automation events."""

from __future__ import annotations

import asyncio
import json
import logging
import unicodedata
from datetime import timedelta
from urllib.parse import quote

from aiohttp import ClientError, ClientTimeout
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from pynina import Nina

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)
API_BASE = "https://warnung.bund.de/api31"
EVENT_WARNING = f"{DOMAIN}_warning"
SEVERITIES = {"Unknown": 0, "Minor": 1, "Moderate": 2, "Severe": 3, "Extreme": 4}
CATEGORIES = (
    "Geo",
    "Met",
    "Safety",
    "Security",
    "Rescue",
    "Fire",
    "Health",
    "Env",
    "Transport",
    "Infra",
    "CBRNE",
    "Other",
)
WARNING_TYPES = ("new_warning", "warning_updated", "warnings_cleared")


def fold_name(text: str) -> str:
    text = text.casefold().replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


async def async_search_regions(hass: HomeAssistant, query: str) -> dict[str, str]:
    """Use the same official regional directory as Home Assistant's NINA integration."""
    key = f"{DOMAIN}_region_directory"
    if key not in hass.data:
        async with asyncio.timeout(70):
            hass.data[key] = await Nina(async_get_clientsession(hass)).get_all_regional_codes()
    terms = fold_name(query).split()
    matches = {
        name: code
        for name, code in hass.data[key].items()
        if all(term in fold_name(name) for term in terms)
    }
    return dict(sorted(matches.items(), key=lambda item: fold_name(item[0])))


def _timestamp(value: str | None):
    result = dt_util.parse_datetime(value) if value else None
    if result is None:
        return None
    return dt_util.as_utc(result)


def parse_warning(data: dict, fallback_id: str) -> dict | None:
    """Normalize German CAP content without executing or rendering remote HTML."""
    if data.get("status") not in {"Actual", "Exercise", "System", "Test", "Draft"}:
        raise ValueError("Invalid CAP status")
    if data.get("status") != "Actual" or data.get("msgType") in {"Cancel", "Ack", "Error"}:
        return None
    infos = data.get("info", [])
    if (
        not isinstance(infos, list)
        or not infos
        or not all(isinstance(item, dict) for item in infos)
    ):
        raise ValueError("Missing CAP info")
    info = next((item for item in infos if item.get("language", "de").startswith("de")), infos[0])
    expires = _timestamp(info.get("expires"))
    if expires is not None and expires <= dt_util.utcnow():
        return None
    sent = _timestamp(data.get("sent"))
    if sent is None or not isinstance(info.get("headline"), str):
        raise ValueError("Missing CAP headline/sent")
    severity = info.get("severity", "Unknown")
    if severity not in SEVERITIES:
        severity = "Unknown"
    return {
        "id": str(data.get("identifier") or fallback_id),
        "headline": info["headline"],
        "severity": severity,
        "categories": info.get("category", []),
        "description": info.get("description", ""),
        "instruction": info.get("instruction", ""),
        "sender": info.get("senderName") or data.get("sender", ""),
        "areas": [item.get("areaDesc", "") for item in info.get("area", [])],
        "sent": sent.isoformat(),
        "start": info.get("onset") or info.get("effective") or data.get("sent"),
        "expires": expires.isoformat() if expires else None,
        "url": info.get("web") or "https://warnung.bund.de/",
        "message_type": data.get("msgType", "Alert"),
        "references": [
            part.split(",")[1]
            for part in str(data.get("references", "")).split()
            if len(part.split(",")) >= 2
        ],
    }


class BBKClient:
    """Small client for official BBK CAP endpoints; no third-party warning relay."""

    def __init__(self, hass: HomeAssistant, region_code: str):
        self.session = async_get_clientsession(hass)
        self.region_code = region_code
        self.cache: dict[str, tuple[str, dict]] = {}
        self.limit = asyncio.Semaphore(4)

    async def _json(self, path: str):
        async with self.session.get(
            f"{API_BASE}/{path}", timeout=ClientTimeout(total=20)
        ) as response:
            response.raise_for_status()
            return await response.json(content_type=None)

    async def async_fetch(self) -> list[dict]:
        dashboard = await self._json(f"dashboard/{self.region_code}.json")
        if not isinstance(dashboard, list) or len(dashboard) > 200:
            raise ValueError("Invalid warning dashboard")
        details = []
        keys = set()
        for item in dashboard:
            identifier = item["payload"]["id"]
            if not isinstance(identifier, str) or not identifier or len(identifier) > 512:
                raise ValueError("Invalid warning identifier")
            if identifier in keys:
                continue
            keys.add(identifier)
            details.append((identifier, json.dumps(item, sort_keys=True)))

        async def fetch(identifier, fingerprint):
            async with self.limit:
                cached = self.cache.get(identifier)
                if cached and cached[0] == fingerprint:
                    return cached[1]
                data = await self._json(f"warnings/{quote(identifier, safe='')}.json")
                if not isinstance(data, dict):
                    raise ValueError("Invalid CAP detail")
                self.cache[identifier] = (fingerprint, data)
                return data

        raw = await asyncio.gather(*(fetch(identifier, fp) for identifier, fp in details))
        self.cache = {key: value for key, value in self.cache.items() if key in keys}
        # CAP updates/cancellations supersede the messages they reference.
        superseded = {
            part.split(",")[1]
            for data in raw
            if data.get("status") == "Actual"
            for part in str(data.get("references", "")).split()
            if len(part.split(",")) >= 2
        }
        result = []
        for (identifier, _), data in zip(details, raw, strict=True):
            parsed = parse_warning(data, identifier)
            if (
                parsed is not None
                and parsed["id"] not in superseded
                and identifier not in superseded
            ):
                result.append(parsed)
        return result


class WarningCoordinator(DataUpdateCoordinator[list[dict]]):
    def __init__(self, hass: HomeAssistant, entry):
        self.settings = {**entry.data, **entry.options}
        self.client = BBKClient(hass, self.settings["region_code"])
        self._previous: dict[str, dict] | None = None
        super().__init__(
            hass,
            _LOGGER,
            name=f"NINA {entry.title}",
            config_entry=entry,
            update_interval=timedelta(seconds=120),
        )

    async def _async_update_data(self):
        try:
            async with asyncio.timeout(60):
                warnings = await self.client.async_fetch()
            threshold = self.settings.get("minimum_severity", "unknown").capitalize()
            categories = {value.lower() for value in self.settings.get("categories", [])}
            warnings = [
                item
                for item in warnings
                if SEVERITIES[item["severity"]] >= SEVERITIES[threshold]
                and (
                    not categories
                    or categories.intersection(value.lower() for value in item["categories"])
                )
            ]
            # Ordering is deterministic even for equal timestamps/severities.
            if self.settings.get("sort_order", "severity") == "newest":
                warnings.sort(
                    key=lambda item: (item["sent"], SEVERITIES[item["severity"]], item["id"]),
                    reverse=True,
                )
            else:
                warnings.sort(
                    key=lambda item: (SEVERITIES[item["severity"]], item["sent"], item["id"]),
                    reverse=True,
                )
            current = {item["id"]: item for item in warnings}
            if self._previous is not None:
                for item in warnings:
                    old = self._previous.get(item["id"])
                    if old is None:
                        updated = any(ref in self._previous for ref in item["references"])
                        self._fire("warning_updated" if updated else "new_warning", item)
                    elif old != item:
                        self._fire("warning_updated", item)
                if self._previous and not current:
                    self._fire("warnings_cleared", None)
            self._previous = current
            return warnings
        except (ClientError, TimeoutError, ValueError, KeyError, TypeError) as err:
            # A failed request never means "no warnings" and never emits a clear event.
            raise UpdateFailed(
                "Amtliche Warnungen konnten nicht vollständig abgerufen werden"
            ) from err

    def _fire(self, kind, warning):
        device = dr.async_get(self.hass).async_get_device(
            identifiers={(DOMAIN, f"nina_{self.config_entry.entry_id}")}
        )
        self.hass.bus.async_fire(
            EVENT_WARNING,
            {
                "type": kind,
                "config_entry_id": self.config_entry.entry_id,
                "device_id": device.id if device else None,
                "location": self.settings["location_name"],
                "region_code": self.settings["region_code"],
                "warning": warning,
            },
        )
