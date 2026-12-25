"""Shared entities for an official-warning location."""

from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class WarningEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.config_entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"nina_{coordinator.config_entry.entry_id}")},
            name=f"NINA {coordinator.settings['location_name']}",
            manufacturer="Bundesamt für Bevölkerungsschutz und Katastrophenhilfe",
            model="Amtliche Warnungen (NINA)",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url="https://warnung.bund.de/",
        )
