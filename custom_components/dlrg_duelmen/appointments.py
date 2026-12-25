"""Read-only appointment tracker for HA calendars and subscribed iCalendar feeds."""

from __future__ import annotations

import asyncio
import logging
from datetime import date, datetime, timedelta
from itertools import islice
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from aiohttp import ClientTimeout
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .statistics import matches, settings_of, terms

_LOGGER = logging.getLogger(__name__)
MAX_ICS_BYTES = 2 * 1024 * 1024


def normalized_url(value):
    url = str(value).strip()
    if url.startswith("webcal://"):
        url = "https://" + url[len("webcal://") :]
    parts = urlsplit(url)
    if (
        parts.scheme not in {"https", "http"}
        or not parts.hostname
        or parts.username
        or parts.password
        or parts.fragment
    ):
        raise ValueError("Invalid calendar URL")
    return url


def as_datetime(value, zone):
    if isinstance(value, dict):
        value = value.get("dateTime", value.get("date"))
    if isinstance(value, datetime):
        return value.replace(tzinfo=zone) if value.tzinfo is None else value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time(), zone)
    text = str(value or "")
    parsed = dt_util.parse_datetime(text)
    if parsed is None:
        raise ValueError("Invalid calendar date")
    return parsed.replace(tzinfo=zone) if parsed.tzinfo is None else parsed


def event_dict(event, zone):
    start_value, end_value = event["start"], event["end"]
    start, end = as_datetime(start_value, zone), as_datetime(end_value, zone)
    if end <= start:
        raise ValueError("Invalid calendar interval")
    return {
        "title": str(event.get("summary") or "Termin"),
        "start": start.isoformat(),
        "end": end.isoformat(),
        "all_day": (isinstance(start_value, date) and not isinstance(start_value, datetime))
        or (isinstance(start_value, str) and len(start_value) == 10),
        "location": str(event.get("location") or ""),
        "description": str(event.get("description") or ""),
    }


def parse_ics(text, start, end, zone):
    """Expand RRULE, EXDATE and moved occurrences with the core's calendar library."""
    from ical.calendar_stream import IcsCalendarStream

    calendar = IcsCalendarStream.calendar_from_ics(text)
    events = list(islice(calendar.timeline_tz(zone).overlapping(start, end), 5001))
    if len(events) > 5000:
        raise ValueError("Too many calendar occurrences")
    return [
        event_dict(
            {
                "summary": item.summary,
                "start": item.start,
                "end": item.end,
                "location": item.location,
                "description": item.description,
            },
            zone,
        )
        for item in events
        if str(getattr(item, "status", "")).upper().split(".")[-1] != "CANCELLED"
    ]


class AppointmentReader:
    def __init__(self, hass, settings):
        self.hass, self.settings = hass, settings

    async def async_read(self):
        zone = ZoneInfo(self.hass.config.time_zone)
        now = dt_util.now(zone)
        end = now + timedelta(days=365)
        if self.settings["source_type"] == "calendar":
            entity_id = self.settings["calendar_entity"]
            state = self.hass.states.get(entity_id)
            if state is None or state.state in {"unavailable", "unknown"}:
                raise ValueError("Calendar is unavailable")
            async with asyncio.timeout(30):
                response = await self.hass.services.async_call(
                    "calendar",
                    "get_events",
                    {
                        "entity_id": entity_id,
                        "start_date_time": now.isoformat(),
                        "end_date_time": end.isoformat(),
                    },
                    blocking=True,
                    return_response=True,
                )
            if not isinstance(response, dict) or not isinstance(
                response.get(entity_id, {}).get("events"), list
            ):
                raise ValueError("Invalid calendar response")
            return [
                event_dict(event, zone)
                for event in response[entity_id]["events"]
                if event.get("status", "").upper() != "CANCELLED"
            ]
        url = normalized_url(self.settings["ics_url"])
        async with async_get_clientsession(self.hass).get(
            url, timeout=ClientTimeout(total=20), max_redirects=3
        ) as response:
            response.raise_for_status()
            if response.content_length is not None and response.content_length > MAX_ICS_BYTES:
                raise ValueError("Calendar feed too large")
            payload = bytearray()
            async for chunk in response.content.iter_chunked(65536):
                payload.extend(chunk)
                if len(payload) > MAX_ICS_BYTES:
                    raise ValueError("Calendar feed too large")
            text = bytes(payload).decode(response.charset or "utf-8-sig")
        return await self.hass.async_add_executor_job(parse_ics, text, now, end, zone)


class AppointmentCoordinator(DataUpdateCoordinator):
    def __init__(self, hass, entry):
        super().__init__(
            hass,
            _LOGGER,
            name=entry.title,
            config_entry=entry,
            update_interval=timedelta(seconds=60),
        )
        self.entry = entry
        self.settings = settings_of(entry)
        self.reader = AppointmentReader(hass, self.settings)
        self.events = []
        self.last_fetch = None

    async def _async_update_data(self):
        now = dt_util.utcnow()
        if self.last_fetch is None or now - self.last_fetch >= timedelta(minutes=5):
            try:
                events = await self.reader.async_read()
            except Exception:
                # Never include a private iCal token, calendar body or URL in logs.
                raise UpdateFailed(
                    "Kalender konnte nicht gelesen werden; Quelle und Berechtigung prüfen"
                ) from None
            self.events = events
            self.last_fetch = now
        filters = terms(self.settings.get("title_filter", "JET"))
        upcoming = [
            event
            for event in self.events
            if as_datetime(event["end"], ZoneInfo(self.hass.config.time_zone)) > now
            and as_datetime(event["start"], ZoneInfo(self.hass.config.time_zone))
            < now + timedelta(days=365)
            and (not filters or any(matches(event["title"], term) for term in filters))
        ]
        upcoming.sort(key=lambda event: dt_util.parse_datetime(event["start"]).timestamp())
        return {
            "appointment_tracker": True,
            "profile_entry_id": self.entry.entry_id,
            "next_event": upcoming[0] if upcoming else None,
            "last_sync": self.last_fetch.isoformat(),
            "lookahead_days": 365,
        }
