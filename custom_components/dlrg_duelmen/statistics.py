"""Permanent, minimal annual alarm archives independent of Recorder retention."""

from __future__ import annotations

import csv
import io
import re
import unicodedata
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .alarm import AlarmCoordinator, alarm_timestamp
from .beta_backend import engine, evaluate

DEFAULT_PROBE_TERMS = "Probe\nProbealarm\nProbealarme\nFunkprobe\nTestalarm"
DEFAULT_CATEGORY_RULES = "Wasserrettung = Wasserrettung, Taucheinsatz\nTechnische Hilfe = TH, Technische Hilfe\nÜbung = Übung, Uebung, Probe, Probealarm, Funkprobe, Testalarm"


def settings_of(entry):
    return {**entry.data, **entry.options}


def fold(text):
    return (
        unicodedata.normalize("NFKC", str(text))
        .casefold()
        .replace("ä", "ae")
        .replace("ö", "oe")
        .replace("ü", "ue")
    )


def terms(text):
    return list(
        dict.fromkeys(fold(term.strip()) for term in re.split(r"[,\n]", text) if term.strip())
    )


def matches(text, term):
    return bool(re.search(r"(?<!\w)" + re.escape(fold(term)) + r"(?!\w)", fold(text)))


def category_rules(text):
    result = []
    for line in text.splitlines():
        if not line.strip():
            continue
        label, separator, value = line.partition("=")
        if not separator or not label.strip() or not value.strip() or len(label.strip()) > 60:
            raise ValueError("Invalid category mapping")
        result.append((label.strip(), terms(value)))
    if len(result) > 30:
        raise ValueError("Too many categories")
    return result


def source_runtime(hass, entry):
    if entry.data.get("module") == "groupalarm":
        coordinator = hass.data.get("dlrg_duelmen_groupalarm", {}).get(entry.entry_id)
        return [coordinator] if coordinator else []
    if entry.data.get("module") == "divera":
        return list(
            hass.data.get("dlrg_duelmen_divera", {})
            .get(entry.data.get("cluster_id"), {})
            .get("coordinator", {})
            .values()
        )
    return []


def source_keys(entry):
    if entry.data.get("module") == "groupalarm":
        return [
            f"groupalarm:{org}"
            for org in entry.options.get("organizations", entry.data.get("organizations", []))
        ]
    if entry.data.get("module") == "divera":
        return [f"divera:{entry.data['cluster_id']}"]
    return []


def historical_alarms(entry, coordinator):
    """All available snapshots, including closed alarms, without extra API calls."""
    if entry.data["module"] == "groupalarm":
        for org_id, org in (coordinator.data or {}).get("organizations", {}).items():
            details = org.get("latest_alarm") or {}
            for summary in org.get("alarms", []):
                if not isinstance(summary, dict) or summary.get("id") is None:
                    continue
                alarm = (
                    {**summary, **details}
                    if str(details.get("id")) == str(summary["id"])
                    else summary
                )
                event = alarm.get("event") or {}
                yield {
                    "id": f"groupalarm:{org_id}:{summary['id']}",
                    "source_key": f"groupalarm:{org_id}",
                    "provider": "groupalarm",
                    "at": summary.get("startDate"),
                    "keyword": event.get("name", "") if isinstance(event, dict) else "",
                }
    else:
        for alarm_id, alarm in (coordinator.data or {}).get("alarm", {}).get("items", {}).items():
            if isinstance(alarm, dict):
                yield {
                    "id": f"divera:{entry.data['cluster_id']}:{alarm_id}",
                    "source_key": f"divera:{entry.data['cluster_id']}",
                    "provider": "divera",
                    "at": alarm.get("date"),
                    "keyword": alarm.get("title", ""),
                }


class StatisticsCoordinator(AlarmCoordinator):
    """Archive never purges records, including after profile unload or removal."""

    def __init__(self, hass, entry):
        super().__init__(hass, entry)
        self.update_interval = timedelta(seconds=30)
        self.settings = settings_of(entry)
        self.store = Store(
            hass, 1, f"dlrg_duelmen.statistics.{entry.entry_id}", private=True, atomic_writes=True
        )
        self.archive = {"records": {}, "bindings": {}, "created_at": dt_util.utcnow().isoformat()}
        self.probe_terms = terms(self.settings.get("probe_terms", DEFAULT_PROBE_TERMS))
        self.rules = category_rules(self.settings.get("category_rules", DEFAULT_CATEGORY_RULES))
        self.source_status = {}
        self._selected_keys = set()
        self._invalid_ids = set()
        self._dirty = False

    async def _async_setup(self):
        stored = await self.store.async_load()
        if stored is not None:
            if (
                not isinstance(stored, dict)
                or not isinstance(stored.get("records"), dict)
                or not isinstance(stored.get("bindings"), dict)
            ):
                raise ValueError("Statistics archive is invalid; refusing to overwrite it")
            self.archive = stored

    def _ingest(self, item):
        timestamp = alarm_timestamp(item.get("at"))
        try:
            at = datetime.fromtimestamp(timestamp, UTC)
        except (ValueError, OverflowError, OSError):
            return False
        if timestamp <= 0 or at > dt_util.utcnow() + timedelta(days=1):
            self._invalid_ids.add(item["id"])
            return False
        old = self.archive["records"].get(item["id"], {})
        keyword = str(item.get("keyword") or "")
        matched = [term for term in self.probe_terms if matches(keyword, term)]
        category = next(
            (label for label, keys in self.rules if any(matches(keyword, term) for term in keys)),
            "Sonstiges",
        )
        record = {
            "at": at.isoformat(),
            "provider": item["provider"],
            "source_key": item["source_key"],
            "probe_terms": matched,
            "category": category,
        }
        if not keyword and old:
            record["probe_terms"] = old.get("probe_terms", [])
            record["category"] = old.get("category", "Sonstiges")
        if old == record:
            return False
        self.archive["records"][item["id"]] = record
        return True

    async def _async_update_data(self):
        if self._stopped:
            return self.data
        changed = self._dirty
        coordinators = []
        self.source_status = {}
        self._selected_keys = set()
        items = []
        for entry_id in self.source_ids:
            source = self.hass.config_entries.async_get_entry(entry_id)
            active = source_runtime(self.hass, source) if source else []
            coordinators.extend(active)
            self.source_status[entry_id] = {
                "name": source.title if source else "Entfernte Quelle",
                "available": bool(active) and all(c.last_update_success for c in active),
            }
            if source:
                keys = source_keys(source)
                if self.archive["bindings"].get(entry_id) != keys:
                    self.archive["bindings"][entry_id] = keys
                    changed = True
            self._selected_keys.update(self.archive["bindings"].get(entry_id, []))
            for coordinator in active:
                if coordinator.last_update_success:
                    items.extend(historical_alarms(source, coordinator))
        self._subscribe(coordinators)
        now = dt_util.now(ZoneInfo(self.hass.config.time_zone))
        rust = await evaluate(
            self.hass, "statistics", {**self._backend_payload(now.year), "items": items}
        )
        if rust is not None:
            self.archive = rust["archive"]
            self._invalid_ids = set(rust["invalid_ids"])
            changed = changed or rust["changed"]
        else:
            for item in items:
                changed = self._ingest(item) or changed
        # Save before publishing new counts. No delayed save that can lose a last alarm.
        if changed:
            self._dirty = True
            await self.store.async_save(self.archive)
            self._dirty = False
        result = rust["report"] if rust is not None else self.report(now.year)
        return {**result, "backend_engine": engine(self.hass)}

    def _backend_payload(self, year):
        if not 1970 <= year <= 9999:
            raise ValueError("Invalid year")
        return {
            "archive": self.archive,
            "selected_keys": sorted(self._selected_keys),
            "probe_terms": self.probe_terms,
            "rules": self.rules,
            "exclude_probes": self.settings.get("exclude_probes", True),
            "year": year,
            "now": dt_util.utcnow().isoformat(),
            "zone": self.hass.config.time_zone,
            "entry_id": self.entry.entry_id,
            "source_status": self.source_status,
            "invalid_ids": sorted(self._invalid_ids),
        }

    async def async_report(self, year):
        rust = await evaluate(self.hass, "report", self._backend_payload(year))
        return {
            **(rust["report"] if rust is not None else self.report(year)),
            "backend_engine": engine(self.hass),
        }

    async def async_export_csv(self, year):
        rust = await evaluate(self.hass, "export", self._backend_payload(year))
        return rust["content"] if rust is not None else self.export_csv(year)

    def _records(self, year=None, include_probes=False):
        zone = ZoneInfo(self.hass.config.time_zone)
        for record in self.archive["records"].values():
            if record["source_key"] not in self._selected_keys:
                continue
            when = dt_util.parse_datetime(record["at"])
            if when is None:
                continue
            local = when.astimezone(zone)
            if year is not None and local.year != year:
                continue
            excluded = self.settings.get("exclude_probes", True) and bool(record.get("probe_terms"))
            if include_probes or not excluded:
                yield record, local, excluded

    def report(self, year):
        if not 1970 <= year <= 9999:
            raise ValueError("Invalid year")
        now = dt_util.now(ZoneInfo(self.hass.config.time_zone))
        archive_years = {
            now.year,
            *(local.year for _, local, _ in self._records(include_probes=True)),
        }
        started = dt_util.parse_datetime(self.archive["created_at"])
        if started:
            archive_years.add(started.astimezone(ZoneInfo(self.hass.config.time_zone)).year)
        years = list(range(max(archive_years), min(archive_years) - 1, -1))
        months, weekdays, hours = [0] * 12, [0] * 7, [0] * 24
        providers, categories = {"groupalarm": 0, "divera": 0}, {}
        total = today = month = excluded_count = 0
        dates = []
        for record, local, excluded in self._records(year, include_probes=True):
            dates.append(local.date().isoformat())
            if excluded:
                excluded_count += 1
                continue
            total += 1
            today += int(local.date() == now.date())
            month += int(local.year == now.year and local.month == now.month)
            months[local.month - 1] += 1
            weekdays[local.weekday()] += 1
            hours[local.hour] += 1
            providers[record["provider"]] += 1
            category = record.get("category", "Sonstiges")
            categories[category] = categories.get(category, 0) + 1
        return {
            "statistics": True,
            "profile_entry_id": self.entry.entry_id,
            "year": year,
            "years": years,
            "period_start": f"{year:04d}-01-01",
            "period_end": f"{year:04d}-12-31",
            "total": total,
            "today": today,
            "month": month,
            "months": months,
            "weekdays": weekdays,
            "hours": hours,
            "providers": providers,
            "categories": categories,
            "excluded_probes": excluded_count,
            "exclude_probes": self.settings.get("exclude_probes", True),
            "created_at": self.archive["created_at"],
            "earliest_available": min(dates) if dates else None,
            "latest_available": max(dates) if dates else None,
            "history_complete": False,
            "source_status": self.source_status,
            "invalid_timestamp_count": len(self._invalid_ids),
        }

    def export_csv(self, year):
        rows = {}
        for record, local, _ in self._records(year):
            key = (local.date().isoformat(), record["provider"], record["category"])
            rows[key] = rows.get(key, 0) + 1
        output = io.StringIO(newline="")
        writer = csv.writer(output, delimiter=";")
        writer.writerow(["Datum", "Quelle", "Kategorie", "Alarmierungen"])
        for (day, provider, category), count in sorted(rows.items()):
            # Defend spreadsheet exports even when an administrator chose a formula-like label.
            safe = (
                "'" + category if category.lstrip().startswith(("=", "+", "-", "@")) else category
            )
            writer.writerow([day, provider, safe, count])
        return output.getvalue()
