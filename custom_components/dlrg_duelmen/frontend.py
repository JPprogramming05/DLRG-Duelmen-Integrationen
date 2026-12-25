"""Publish and register the NINA dashboard module once per HA process."""

import json
from pathlib import Path
from urllib.parse import urlsplit

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.const import EVENT_LOVELACE_UPDATED

ALARM_CARD_PATH = "/dlrg_duelmen/alarm/dlrg-alarmdisplay-card.js"
CARD_PATH = "/dlrg_duelmen/nina/dlrg-nina-cards.js"
DATA_KEY = "dlrg_duelmen_nina_frontend"


def _own_url(url):
    parts = urlsplit(url)
    return not parts.scheme and not parts.netloc and parts.path == CARD_PATH


async def async_setup_frontend(hass):
    if DATA_KEY in hass.data:
        return
    root = Path(__file__).parent
    version = json.loads(await hass.async_add_executor_job((root / "manifest.json").read_text))[
        "version"
    ]
    await _async_register_module(hass, root, version, ALARM_CARD_PATH, "dlrg-alarmdisplay-card.js")
    await _async_register_module(
        hass, root, version, "/dlrg_duelmen/workspace/dlrg-workspace.js", "dlrg-workspace.js"
    )
    url = f"{CARD_PATH}?v={version}"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_PATH, str(root / "assets/dlrg-nina-cards.js"), True)]
    )
    resources = hass.data[LOVELACE_DATA].resources
    if isinstance(resources, ResourceStorageCollection):
        await resources.async_get_info()
        matches = [item for item in resources.async_items() if _own_url(item["url"])]
        changed = False
        if matches:
            first = matches[0]
            if first["url"] != url or first["type"] != "module":
                await resources.async_update_item(first["id"], {"url": url, "res_type": "module"})
                changed = True
            for duplicate in matches[1:]:
                await resources.async_delete_item(duplicate["id"])
                changed = True
        else:
            await resources.async_create_item({"url": url, "res_type": "module"})
            changed = True
        if changed:
            hass.bus.async_fire(EVENT_LOVELACE_UPDATED, {"url_path": None})
    frontend.add_extra_js_url(hass, url)
    hass.data[DATA_KEY] = url


async def _async_register_module(hass, root, version, path, filename):
    url = f"{path}?v={version}"
    await hass.http.async_register_static_paths(
        [StaticPathConfig(path, str(root / "assets" / filename), True)]
    )
    resources = hass.data[LOVELACE_DATA].resources
    if isinstance(resources, ResourceStorageCollection):
        await resources.async_get_info()
        matches = [
            item
            for item in resources.async_items()
            if urlsplit(item["url"]).path == path
            and not urlsplit(item["url"]).netloc
            and not urlsplit(item["url"]).scheme
        ]
        if matches:
            if matches[0]["url"] != url or matches[0]["type"] != "module":
                await resources.async_update_item(
                    matches[0]["id"], {"url": url, "res_type": "module"}
                )
            for duplicate in matches[1:]:
                await resources.async_delete_item(duplicate["id"])
        else:
            await resources.async_create_item({"url": url, "res_type": "module"})
        hass.bus.async_fire(EVENT_LOVELACE_UPDATED, {"url_path": None})
    frontend.add_extra_js_url(hass, url)
