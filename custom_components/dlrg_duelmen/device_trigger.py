"""Native visual automation triggers for BBK warnings."""

import voluptuous as vol
from homeassistant.components.device_automation import (
    DEVICE_TRIGGER_BASE_SCHEMA,
    InvalidDeviceAutomationConfig,
)
from homeassistant.components.homeassistant.triggers import event as event_trigger
from homeassistant.helpers import device_registry as dr

from .const import DOMAIN
from .warnings import EVENT_WARNING, WARNING_TYPES

TRIGGER_SCHEMA = DEVICE_TRIGGER_BASE_SCHEMA.extend({vol.Required("type"): vol.In(WARNING_TYPES)})


async def async_get_triggers(hass, device_id):
    device = dr.async_get(hass).async_get(device_id)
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
    if not await async_get_triggers(hass, config["device_id"]):
        raise InvalidDeviceAutomationConfig("Kein NINA-Warngerät")
    event_config = event_trigger.TRIGGER_SCHEMA(
        {
            "platform": "event",
            "event_type": EVENT_WARNING,
            "event_data": {"device_id": config["device_id"], "type": config["type"]},
        },
    )
    return await event_trigger.async_attach_trigger(
        hass, event_config, action, trigger_info, platform_type="device"
    )
