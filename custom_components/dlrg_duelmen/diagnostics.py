"""Redacted diagnostic information for Samsung Flip Integration."""

from __future__ import annotations

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import SamsungTVMDCConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: SamsungTVMDCConfigEntry
) -> dict:
    """Never include TLS PINs or identifying device addresses in diagnostics."""
    if entry.data.get("module") == "nina":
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
    }
