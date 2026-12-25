"""Native visual automation triggers for BBK warnings."""

import voluptuous as vol
from homeassistant.components.device_automation import (
    DEVICE_TRIGGER_BASE_SCHEMA,
    InvalidDeviceAutomationConfig,
)
from homeassistant.components.homeassistant.triggers import event as event_trigger
from homeassistant.helpers import device_registry as dr

from .alarm import ALARM_TYPES, EVENT_ALARM
from .const import DOMAIN
from .modules.divera import device_trigger as divera_triggers
from .warnings import EVENT_WARNING, WARNING_TYPES

TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend(
    {
        vol.Required("type"): vol.In(
            set(WARNING_TYPES) | ALARM_TYPES | divera_triggers.LIFECYCLE_TRIGGER_TYPES
        )
    }
)


async def async_get_triggers(hass, device_id):
    device = dr.async_get(hass).async_get(device_id)
    if device and any(
        domain == DOMAIN and identifier.startswith("alarmdisplay_")
        for domain, identifier in device.identifiers
    ):
        return [
            {"platform": "device", "domain": DOMAIN, "device_id": device_id, "type": kind}
            for kind in sorted(ALARM_TYPES)
        ]
    if device and any(
        domain == DOMAIN and identifier.startswith("divera_")
        for domain, identifier in device.identifiers
    ):
        return await divera_triggers.async_get_triggers(hass, device_id)
    if not device or not any(
        domain == DOMAIN and identifier.startswith("nina_")
        for domain, identifier in device.identifiers
    ):
        return []
    return [
        {"platform": "device", "domain": DOMAIN, "device_id": device_id, "type": kind}
        for kind in WARNING_TYPES
    ]


async def async_attach_trigger(hass, config, action, trigger_info):
    triggers = await async_get_triggers(hass, config["device_id"])
    if not any(item["type"] == config["type"] for item in triggers):
        raise InvalidDeviceAutomationConfig("Unbekannter Auslöser für dieses Gerät")
    device = dr.async_get(hass).async_get(config["device_id"])
    if any(
        domain == DOMAIN and identifier.startswith("divera_")
        for domain, identifier in device.identifiers
    ):
        return await divera_triggers.async_attach_trigger(hass, config, action, trigger_info)
    event_type = (
        EVENT_ALARM
        if any(
            domain == DOMAIN and identifier.startswith("alarmdisplay_")
            for domain, identifier in device.identifiers
        )
        else EVENT_WARNING
    )
    event_config = event_trigger.TRIGGER_SCHEMA(
        {
            "platform": "event",
            "event_type": event_type,
            "event_data": {"device_id": config["device_id"], "type": config["type"]},
        },
    )
    return await event_trigger.async_attach_trigger(
        hass, event_config, action, trigger_info, platform_type="device"
    )


async def async_get_trigger_capabilities(hass, config):
    return {}
