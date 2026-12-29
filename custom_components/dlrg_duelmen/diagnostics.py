"""Redacted diagnostic information for Samsung Flip Integration."""

from __future__ import annotations

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import SamsungTVMDCConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SamsungTVMDCConfigEntry
) -> dict:
    """Never include TLS PINs or identifying device addresses in diagnostics."""
    module = entry.data.get("module")
    if module in {"statistics", "jet"}:
        runtime = entry.runtime_data
        return {
            "module": module,
            "available": runtime.last_update_success,
            "archive_record_count": len(runtime.archive["records"])
            if module == "statistics"
            else None,
        }
    if module in {"groupalarm", "divera", "alarmdisplay"}:
        runtime = getattr(entry, "runtime_data", None)
        if module == "alarmdisplay":
            data = runtime.data or {}
            return {
                "module": module,
                "status": data.get("status"),
                "incident_count": len(data.get("incidents", [])),
                "source_count": len(data.get("source_status", {})),
            }
        coordinators = (
            list(runtime.values())
            if module == "divera" and runtime
            else [runtime]
            if runtime
            else []
        )
        return {
            "module": module,
            "coordinator_count": len(coordinators),
            "availability": [c.last_update_success for c in coordinators],
        }
    if module == "nina":
        coordinator = entry.runtime_data
        return {
            "module": "nina",
            "available": coordinator.last_update_success,
            "warning_count": len(coordinator.data or []),
            "settings": async_redact_data(coordinator.settings, {"region_code", "location_name"}),
        }
    runtime = entry.runtime_data
    return {
        "data": async_redact_data(dict(entry.data), {"host", "pin"}),
        "options": async_redact_data(dict(entry.options), {"host", "pin"}),
        "available": runtime.coordinator.last_update_success,
        "unsupported_queries": sorted(runtime.device.unsupported),
        "mdc_capabilities": runtime.coordinator.capability_status,
    }
