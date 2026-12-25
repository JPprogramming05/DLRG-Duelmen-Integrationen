# SPDX-License-Identifier: Apache-2.0
# Adapted from moehrem/DiveraControl 2.2.0; see NOTICE.
"""Lifecycle of the bundled DIVERA provider."""

import asyncio

from homeassistant.const import Platform
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from .alarm_event import DiveraAlarmEventBusManager
from .const import D_CLUSTER_ID, D_COORDINATOR, D_RELATIONS_KEY, DATA_KEY, DOMAIN
from .coordinator import DiveraCoordinator
from .service import async_register_services

PLATFORMS = [
    Platform.CALENDAR,
    Platform.DEVICE_TRACKER,
    Platform.EVENT,
    Platform.SELECT,
    Platform.SENSOR,
]


async def async_setup(hass, config):
    async_register_services(hass, DOMAIN)
    return True


async def async_setup_entry(hass, entry):
    relations = entry.data.get(D_RELATIONS_KEY, {})
    if not relations:
        raise ConfigEntryNotReady("No DIVERA user relations configured")
    coordinators = {
        str(ucr_id): DiveraCoordinator(hass, entry, str(ucr_id)) for ucr_id in relations
    }
    # All configured users must initialize: silently dropping one could hide its alarms.
    results = await asyncio.gather(
        *(c.async_config_entry_first_refresh() for c in coordinators.values()),
        return_exceptions=True,
    )
    for result in results:
        if isinstance(result, ConfigEntryAuthFailed):
            raise result
        if isinstance(result, BaseException):
            raise ConfigEntryNotReady("DIVERA account could not be loaded") from result
    hass.data.setdefault(DATA_KEY, {})[entry.data[D_CLUSTER_ID]] = {D_COORDINATOR: coordinators}
    entry.runtime_data = coordinators
    entry.async_on_unload(entry.add_update_listener(_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    for coordinator in coordinators.values():
        manager = DiveraAlarmEventBusManager(hass, coordinator)
        manager.start()
        entry.async_on_unload(manager.stop)
    return True


async def _reload(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass, entry):
    if await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data.get(DATA_KEY, {}).pop(entry.data[D_CLUSTER_ID], None)
        return True
    return False


async def async_remove_config_entry_device(hass, entry, device):
    ucr_id = next(
        (
            value.removeprefix("divera_")
            for domain, value in device.identifiers
            if domain == DOMAIN and value.startswith("divera_")
        ),
        None,
    )
    relations = dict(entry.data[D_RELATIONS_KEY])
    if ucr_id not in relations or len(relations) <= 1:
        return False
    relations.pop(ucr_id)
    hass.config_entries.async_update_entry(entry, data={**entry.data, D_RELATIONS_KEY: relations})
    await hass.config_entries.async_reload(entry.entry_id)
    return True
