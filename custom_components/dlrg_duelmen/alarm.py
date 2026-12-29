"""Normalize provider snapshots and expose a shared, read-only alarm display."""

from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from homeassistant.core import callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .beta_backend import engine, evaluate
from .const import DOMAIN
from .modules.groupalarm.utils import is_alarm_active

_LOGGER = logging.getLogger(__name__)
EVENT_ALARM = f"{DOMAIN}_alarm"
ALARM_TYPES = {"alarm_received", "alarm_updated", "alarm_active", "alarms_cleared"}


def _text(value):
    return str(value).strip() if value is not None else ""


def alarm_timestamp(value):
    """Compare ISO timestamps and DIVERA Unix dates on the same timeline."""
    if value in (None, ""):
        return 0
    try:
        return float(value)
    except (TypeError, ValueError):
        try:
            parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
            return (parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed).timestamp()
        except (ValueError, TypeError, OverflowError):
            return 0


def normalize_groupalarm(entry, coordinator):
    """Use fresh summary end dates even when detail data is cached."""
    incidents = []
    for org_id, org in (coordinator.data or {}).get("organizations", {}).items():
        for summary in org.get("alarms", []):
            if not isinstance(summary, dict) or not is_alarm_active(summary):
                continue
            alarm_id = summary.get("id")
            if alarm_id is None:
                continue
            details = org.get("latest_alarm") or {}
            alarm = {**summary, **details} if str(details.get("id")) == str(alarm_id) else summary
            event = alarm.get("event") or {}
            optional = alarm.get("optionalContent") or {}
            incidents.append(
                {
                    "id": f"groupalarm:{org_id}:{alarm_id}",
                    "provider": "groupalarm",
                    "source": "GroupAlarm",
                    "entry_id": entry.entry_id,
                    "alarm_id": str(alarm_id),
                    "unit": _text(coordinator.org_info.get(int(org_id), {}).get("name")),
                    "keyword": _text(event.get("name")) if isinstance(event, dict) else "",
                    "message": _text(alarm.get("message")),
                    "address": _text(optional.get("address")),
                    "latitude": optional.get("latitude"),
                    "longitude": optional.get("longitude"),
                    "started_at": summary.get("startDate"),
                    "updated_at": alarm.get("updatedAt"),
                }
            )
    return incidents


def normalize_divera(entry, coordinators):
    """DIVERA title is the dispatch keyword; text contains the detailed message.

    Several users can receive the same cluster alarm. Collapse only this exact
    provider/cluster/alarm identity, never unrelated sources by time or wording.
    """
    incidents = {}
    for coordinator in coordinators.values():
        for alarm_id, alarm in (coordinator.data or {}).get("alarm", {}).get("items", {}).items():
            if not isinstance(alarm, dict) or alarm.get("closed", True):
                continue
            key = f"divera:{entry.data['cluster_id']}:{alarm_id}"
            candidate = {
                "id": key,
                "provider": "divera",
                "source": "DIVERA 24/7",
                "entry_id": entry.entry_id,
                "alarm_id": str(alarm_id),
                "unit": _text(entry.data.get("cluster_name")),
                "keyword": _text(alarm.get("title")),
                "message": _text(alarm.get("text")),
                "address": _text(alarm.get("address")),
                "latitude": alarm.get("lat"),
                "longitude": alarm.get("lng"),
                "started_at": alarm.get("date"),
                "updated_at": alarm.get("ts"),
                "stale": not coordinator.last_update_success,
            }
            previous = incidents.get(key, {})
            if previous and not previous.get("stale", True) and candidate["stale"]:
                candidate, previous = previous, candidate
            # Fill missing information across account views of the same alarm.
            incidents[key] = {
                field: value if value not in (None, "") else previous.get(field, value)
                for field, value in candidate.items()
            }
    return list(incidents.values())


class AlarmCoordinator(DataUpdateCoordinator):
    """Listen to providers; periodic reconciliation makes source reloads visible.

    This coordinator never requests the external API itself. Provider polling
    intervals remain those of the original integrations.
    """

    def __init__(self, hass, entry):
        super().__init__(
            hass,
            _LOGGER,
            name=entry.title,
            config_entry=entry,
            update_interval=timedelta(seconds=5),
        )
        self.entry = entry
        self.source_ids = tuple(entry.options.get("sources", entry.data.get("sources", [])))
        self._subscriptions = {}
        self._cache = {}
        self._primed = set()
        self._started = False
        self._stopped = False
        entry.async_on_unload(self._stop)

    @callback
    def _stop(self):
        self._stopped = True
        for unsubscribe in self._subscriptions.values():
            unsubscribe()
        self._subscriptions.clear()

    def _subscribe(self, coordinators):
        current = set(coordinators)
        for old in set(self._subscriptions) - current:
            self._subscriptions.pop(old)()
        for coordinator in current - set(self._subscriptions):
            self._subscriptions[coordinator] = coordinator.async_add_listener(self._source_updated)

    @callback
    def _source_updated(self):
        self.hass.async_create_task(self.async_request_refresh())

    async def _async_update_data(self):
        if self._stopped:
            return self.data
        sources, all_coordinators = {}, []
        new_incidents = []
        unprimed = set()
        for source_id in self.source_ids:
            entry = self.hass.config_entries.async_get_entry(source_id)
            provider = entry.data.get("module") if entry else None
            runtime = None
            if entry is not None:
                if provider == "groupalarm":
                    runtime = self.hass.data.get("dlrg_duelmen_groupalarm", {}).get(source_id)
                    coordinators = [runtime] if runtime else []
                elif provider == "divera":
                    runtime = (
                        self.hass.data.get("dlrg_duelmen_divera", {})
                        .get(entry.data.get("cluster_id"), {})
                        .get("coordinator")
                    )
                    coordinators = list(runtime.values()) if runtime else []
                else:
                    coordinators = []
            else:
                coordinators = []
            all_coordinators.extend(coordinators)
            available = bool(coordinators) and all(c.last_update_success for c in coordinators)
            sources[source_id] = {
                "name": entry.title if entry else "Entfernte Quelle",
                "provider": provider,
                "available": available,
            }
            usable = bool(coordinators) and any(c.last_update_success for c in coordinators)
            if usable:
                if source_id not in self._primed:
                    unprimed.add(source_id)
                self._primed.add(source_id)
                self._cache[source_id] = (
                    normalize_groupalarm(entry, runtime)
                    if provider == "groupalarm"
                    else normalize_divera(entry, runtime)
                )
            new_incidents.extend(
                {**alarm, "stale": not usable or alarm.get("stale", not available)}
                for alarm in self._cache.get(source_id, [])
            )
        self._subscribe(all_coordinators)
        rust = await evaluate(
            self.hass,
            "alarms",
            {
                "incidents": new_incidents,
                "source_status": sources,
                "previous": (self.data or {}).get("incidents", []),
                "unprimed": sorted(unprimed),
                "started": self._started,
            },
        )
        if rust is not None:
            for event in rust["events"]:
                self._fire(event["type"], event["incident"])
            self._started = True
            return {**rust["data"], "backend_engine": "rust"}
        incidents = sorted(
            new_incidents,
            key=lambda a: (alarm_timestamp(a.get("started_at")), a["id"]),
            reverse=True,
        )
        all_available = bool(sources) and all(s["available"] for s in sources.values())
        status = (
            ("active" if incidents else "idle")
            if all_available
            else ("partial" if any(s["available"] for s in sources.values()) else "unavailable")
        )
        result = {
            "incidents": incidents,
            "source_status": sources,
            "all_available": all_available,
            "status": status,
            "alarm_display": True,
            "backend_engine": engine(self.hass),
        }
        if self._started:
            previous = {alarm["id"]: alarm for alarm in (self.data or {}).get("incidents", [])}
            new = {alarm["id"]: alarm for alarm in incidents}
            fresh = [
                alarm
                for key, alarm in new.items()
                if key not in previous and not alarm["stale"] and alarm["entry_id"] not in unprimed
            ]
            for alarm in fresh:
                self._fire("alarm_received", alarm)
            for key, alarm in new.items():
                old = previous.get(key)
                if (
                    old
                    and not alarm["stale"]
                    and any(
                        old.get(field) != alarm.get(field)
                        for field in ("keyword", "message", "address", "latitude", "longitude")
                    )
                ):
                    self._fire("alarm_updated", alarm)
            if fresh and not previous:
                self._fire("alarm_active", fresh[0])
            if previous and not new and all_available:
                self._fire("alarms_cleared", None)
        self._started = True
        return result

    def _fire(self, kind, incident):
        device = dr.async_get(self.hass).async_get_device(
            identifiers={(DOMAIN, f"alarmdisplay_{self.entry.entry_id}")}
        )
        if device:
            self.hass.bus.async_fire(
                EVENT_ALARM,
                {
                    "device_id": device.id,
                    "type": kind,
                    "incident": incident,
                    "config_entry_id": self.entry.entry_id,
                },
            )
