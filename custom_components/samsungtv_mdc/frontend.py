"""Register the announcement card with Home Assistant's dashboard resources."""

from __future__ import annotations

from urllib.parse import urlsplit

from homeassistant.components import frontend
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.const import EVENT_LOVELACE_UPDATED
from homeassistant.core import HomeAssistant

CARD_PATH = "/dlrg_duelmen/assets/dlrg-announcement-card.js"


def _is_card_url(url: str) -> bool:
    """Only manage this integration's local module, never third-party URLs."""
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return not parts.scheme and not parts.netloc and parts.path == CARD_PATH


async def async_register_card(hass: HomeAssistant, version: str) -> None:
    """Keep one versioned dashboard resource and load it outside dashboards too."""
    url = f"{CARD_PATH}?v={version}"
    resources = hass.data[LOVELACE_DATA].resources
    if isinstance(resources, ResourceStorageCollection):
        # Resources are otherwise loaded lazily when the first dashboard opens.
        await resources.async_get_info()
        existing = [item for item in resources.async_items() if _is_card_url(item["url"])]
        changed = False
        if existing:
            item = existing[0]
            if item["url"] != url or item["type"] != "module":
                await resources.async_update_item(item["id"], {"url": url, "res_type": "module"})
                changed = True
            for duplicate in existing[1:]:
                await resources.async_delete_item(duplicate["id"])
                changed = True
        else:
            await resources.async_create_item({"url": url, "res_type": "module"})
            changed = True
        if changed:
            hass.bus.async_fire(EVENT_LOVELACE_UPDATED, {"url_path": None})

    # Also supports YAML-managed resources without editing the user's YAML.
    frontend.add_extra_js_url(hass, url)
