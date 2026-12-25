# SPDX-License-Identifier: Apache-2.0
# Copyright 2026 Lennox Matzerath (GamingonTour1)
# Adapted for DLRG Dülmen; see NOTICE.

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import GroupAlarmAPI
from .const import (
    CONF_ALARMED_SCAN_INTERVAL,
    CONF_API_TOKEN,
    CONF_APPOINTMENT_LOOKAHEAD_DAYS,
    CONF_ENABLE_APPOINTMENTS,
    CONF_HUB_NAME,
    CONF_ORGANIZATIONS,
    CONF_SCAN_INTERVAL,
    DATA_KEY,
    DEFAULT_ALARMED_SCAN_INTERVAL,
    DEFAULT_APPOINTMENT_LOOKAHEAD_DAYS,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)
from .coordinator import GroupAlarmCoordinator
from .services import async_setup_services

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = ["sensor", "binary_sensor", "calendar", "button"]


async def async_setup(hass: HomeAssistant, config: dict):
    hass.data.setdefault(DATA_KEY, {})
    async_setup_services(hass)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry):
    session = async_get_clientsession(hass)

    api = GroupAlarmAPI(
        session=session,
        api_token=entry.data[CONF_API_TOKEN],
    )

    coordinator = GroupAlarmCoordinator(
        hass=hass,
        api=api,
        hub_name=entry.data[CONF_HUB_NAME],
        orgs=entry.options.get(
            CONF_ORGANIZATIONS,
            entry.data.get(CONF_ORGANIZATIONS, []),
        ),
        enable_appointments=entry.options.get(
            CONF_ENABLE_APPOINTMENTS,
            False,
        ),
        scan_interval=entry.options.get(
            CONF_SCAN_INTERVAL,
            DEFAULT_SCAN_INTERVAL,
        ),
        appointment_lookahead_days=entry.options.get(
            CONF_APPOINTMENT_LOOKAHEAD_DAYS,
            DEFAULT_APPOINTMENT_LOOKAHEAD_DAYS,
        ),
        alarmed_scan_interval=entry.options.get(
            CONF_ALARMED_SCAN_INTERVAL,
            DEFAULT_ALARMED_SCAN_INTERVAL,
        ),
        config_entry=entry,
    )

    await coordinator.async_config_entry_first_refresh()

    _async_set_account_unique_id(hass, entry, coordinator.user_id)

    hass.data.setdefault(DATA_KEY, {})
    hass.data[DATA_KEY][entry.entry_id] = coordinator
    entry.runtime_data = coordinator

    entry.async_on_unload(entry.add_update_listener(update_listener))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    coordinator.async_start_alarmed_polling()
    entry.async_on_unload(coordinator.async_stop_alarmed_polling)

    _async_remove_stale_devices(hass, entry, coordinator.orgs)

    return True


def _async_set_account_unique_id(hass: HomeAssistant, entry: ConfigEntry, user_id):
    """Entries created before 2.7.1 have no unique ID: use the account ID."""

    if entry.unique_id or not user_id:
        return

    unique_id = f"groupalarm_{user_id}"

    if any(other.unique_id == unique_id for other in hass.config_entries.async_entries(DOMAIN)):
        return

    hass.config_entries.async_update_entry(entry, unique_id=unique_id)


def _async_remove_stale_devices(hass: HomeAssistant, entry: ConfigEntry, orgs):
    """Remove devices of organizations that are no longer selected.

    Devices of selected organizations are kept, so that their entities keep
    area, labels and other settings across reloads and updates.
    """

    dev_reg = dr.async_get(hass)
    wanted = {(DOMAIN, f"org_{int(org_id)}") for org_id in orgs}
    wanted.add((DOMAIN, f"groupalarm_hub_{entry.entry_id}"))

    for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id):
        if not device.identifiers & wanted:
            dev_reg.async_remove_device(device.id)


async def update_listener(hass: HomeAssistant, entry: ConfigEntry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry):

    unload_ok = await hass.config_entries.async_unload_platforms(
        entry,
        PLATFORMS,
    )

    if unload_ok:
        hass.data.get(DATA_KEY, {}).pop(entry.entry_id, None)

    return unload_ok
