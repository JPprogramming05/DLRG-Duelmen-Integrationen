"""Binary sensors for Samsung Flip Integration."""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity

from .const import PanelState
from .entity import SamsungMDCEntity
from .warning_entity import WarningEntity

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import SamsungTVMDCConfigEntry
    from .coordinator import SamsungMDCDataUpdateCoordinator


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: SamsungTVMDCConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up Samsung MDC binary sensors."""
    from .providers import async_setup_provider_platform

    if await async_setup_provider_platform(_hass, entry, async_add_entities, "binary_sensor"):
        return
    if entry.data.get("module") == "alarmdisplay":
        from .alarm_entity import AlarmBinarySensor

        async_add_entities([AlarmBinarySensor(entry.runtime_data)])
        return

    if entry.data.get("module") == "nina":
        async_add_entities([NinaWarningBinarySensor(entry.runtime_data)])
        return
    coordinator = entry.runtime_data.coordinator
    async_add_entities([SamsungMDCPowerBinarySensor(coordinator, entry.runtime_data.device_id)])


class SamsungMDCPowerBinarySensor(SamsungMDCEntity, BinarySensorEntity):
    """Binary sensor tracking display power state."""

    _attr_translation_key = "power"

    def __init__(self, coordinator: SamsungMDCDataUpdateCoordinator, device_id: str) -> None:
        """Initialize power binary sensor."""
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{device_id}-power"

    @property
    def is_on(self) -> bool:
        """Return whether the display is on."""
        if not hasattr(self.coordinator, "panel_state"):
            return False
        panel_state = self.coordinator.panel_state
        return panel_state in (PanelState.ON, PanelState.STARTING)


class NinaWarningBinarySensor(WarningEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator):
        super().__init__(coordinator, "warning")

    @property
    def is_on(self):
        return bool(self.coordinator.data)

    @property
    def extra_state_attributes(self):
        return {
            "region_code": self.coordinator.settings["region_code"],
            "location": self.coordinator.settings["location_name"],
            "warnings": self.coordinator.data,
        }
