"""Redacted diagnostic information for Samsung Flip Integration."""

from __future__ import annotations

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import SamsungTVMDCConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SamsungTVMDCConfigEntry
) -> dict:
    """Never include TLS PINs or identifying device addresses in diagnostics."""
    if entry.data.get("module") == "announcements":
        from .announcements import DATA_KEY

        manager = hass.data[DATA_KEY]
        return {
            "module": "announcements",
            "enabled": manager.enabled,
            "profile_count": len(manager.profiles),
            "queued": manager.queue.qsize(),
        }
    runtime = entry.runtime_data
    return {
        "data": async_redact_data(dict(entry.data), {"host", "pin"}),
        "options": async_redact_data(dict(entry.options), {"host", "pin"}),
        "available": runtime.coordinator.last_update_success,
        "unsupported_queries": sorted(runtime.device.unsupported),
    }
