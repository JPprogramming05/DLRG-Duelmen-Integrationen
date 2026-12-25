"""Supported registry migration and removal of the discontinued card."""

import asyncio
from urllib.parse import urlsplit

from homeassistant.components import frontend
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import EVENT_COMPONENT_LOADED, EVENT_HOMEASSISTANT_STOP
from homeassistant.core import callback
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN

LEGACY_DOMAIN = "samsungtv_mdc"
OLD_CARD_PATH = "/dlrg_duelmen/assets/dlrg-announcement-card.js"


def _old_card(url):
    try:
        parts = urlsplit(url)
    except (ValueError, TypeError):
        return False
    return (
        parts.scheme in {"", "http", "https"}
        and parts.path.rsplit("/", 1)[-1] == "dlrg-announcement-card.js"
    )


@callback
def async_install_legacy_cleanup_listener(hass):
    """An old display component can re-register its card after our own setup."""
    key = f"{DOMAIN}_legacy_cleanup_listener"
    if key in hass.data:
        return

    async def component_loaded(event):
        if event.data.get("component") == LEGACY_DOMAIN:
            await async_cleanup_announcements(hass)

    unsubscribe = hass.bus.async_listen(EVENT_COMPONENT_LOADED, component_loaded)
    hass.data[key] = unsubscribe

    @callback
    def stop(event):
        unsubscribe()

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop)


async def async_cleanup_announcements(hass):
    """Stop removed entries and retire only our old card's resources."""
    lock = hass.data.setdefault(f"{DOMAIN}_legacy_cleanup_lock", asyncio.Lock())
    async with lock:
        for entry in list(hass.config_entries.async_entries(LEGACY_DOMAIN)):
            if entry.data.get("module") == "announcements":
                await hass.config_entries.async_remove(entry.entry_id)
        if hass.services.has_service(LEGACY_DOMAIN, "announce"):
            hass.services.async_remove(LEGACY_DOMAIN, "announce")
        resources = hass.data[LOVELACE_DATA].resources
        if isinstance(resources, ResourceStorageCollection):
            await resources.async_get_info()
            for item in list(resources.async_items()):
                if _old_card(item["url"]):
                    await resources.async_delete_item(item["id"])
        for url in list(hass.data[frontend.DATA_EXTRA_MODULE_URL].urls):
            if _old_card(url):
                frontend.remove_extra_js_url(hass, url)


async def async_migrate_display(hass, entry):
    """Preserve entity IDs/device IDs when a user imports an old display entry."""
    legacy_id = entry.data.get("legacy_entry_id")
    if not legacy_id:
        return
    old = hass.config_entries.async_get_entry(legacy_id)
    if old is not None:
        if old.domain != LEGACY_DOMAIN or old.data.get("module") == "announcements":
            raise ConfigEntryNotReady("Ungültiger alter Display-Eintrag")
        if old.state is not ConfigEntryState.NOT_LOADED:
            if not await hass.config_entries.async_unload(old.entry_id):
                raise ConfigEntryNotReady(
                    "Altes Display zuerst entladen oder Home Assistant neu starten"
                )
        entities = er.async_get(hass)
        old_entities = er.async_entries_for_config_entry(entities, legacy_id)
        for item in old_entities:
            collision = entities.async_get_entity_id(item.domain, DOMAIN, item.unique_id)
            if collision and collision != item.entity_id:
                raise ConfigEntryNotReady("Display bereits vorhanden; doppelte Einrichtung prüfen")
        devices = dr.async_get(hass)
        for device in dr.async_entries_for_config_entry(devices, legacy_id):
            identifiers = {
                (DOMAIN if domain == LEGACY_DOMAIN else domain, value)
                for domain, value in device.identifiers
            }
            devices.async_update_device(
                device.id, add_config_entry_id=entry.entry_id, new_identifiers=identifiers
            )
        for item in old_entities:
            # After unload, only an orphaned/restored placeholder may still exist.
            hass.states.async_remove(item.entity_id)
            entities.async_update_entity_platform(
                item.entity_id, DOMAIN, new_config_entry_id=entry.entry_id
            )
        await hass.config_entries.async_remove(legacy_id)
    hass.config_entries.async_update_entry(
        entry, data={key: value for key, value in entry.data.items() if key != "legacy_entry_id"}
    )
