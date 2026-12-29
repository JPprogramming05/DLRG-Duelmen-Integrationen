"""Ticker text entity for Samsung Flip Integration."""

from __future__ import annotations

from typing import TYPE_CHECKING, ClassVar

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity

from .const import PanelState
from .entity import SamsungMDCEntity
from .mdc_entities import MDCDiscoveryStatus, async_add_discovered, detected_sensors
from .warning_entity import WarningEntity
from .warnings import SEVERITIES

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
    """Set up Samsung MDC text entities."""
    from .providers import async_setup_provider_platform

    if await async_setup_provider_platform(_hass, entry, async_add_entities, "sensor"):
        return
    if entry.data.get("module") in {"statistics", "jet"}:
        from .workspace_entity import WorkspaceEntity

        keys = ("today", "month", "year") if entry.data["module"] == "statistics" else ("next",)
        async_add_entities([WorkspaceEntity(entry.runtime_data, key) for key in keys])
        return
    if entry.data.get("module") == "alarmdisplay":
        from .alarm_entity import AlarmSensor

        async_add_entities(
            [
                AlarmSensor(entry.runtime_data, key)
                for key in (
                    "alarm_status",
                    "alarm_count",
                    "alarm_keyword",
                    "alarm_message",
                    "alarm_address",
                )
            ]
        )
        return

    if entry.data.get("module") == "nina":
        async_add_entities(
            [
                NinaWarningSensor(entry.runtime_data, key)
                for key in ("warning_count", "warning_headline", "warning_severity")
            ]
        )
        return
    coordinator = entry.runtime_data.coordinator
    device_id = entry.runtime_data.device_id
    async_add_entities(
        [
            SamsungMDCPanelStateSensor(coordinator, device_id),
            MDCDiscoveryStatus(entry.runtime_data),
        ]
    )
    async_add_discovered(entry, async_add_entities, detected_sensors(entry.runtime_data))


class SamsungMDCPanelStateSensor(SamsungMDCEntity, SensorEntity):
    """Enum sensor reporting the display panel state."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_translation_key = "panel_state"
    _attr_icon = "mdi:television"
    _attr_options: ClassVar[list[str]] = [state.value for state in PanelState]

    def __init__(
        self,
        coordinator: SamsungMDCDataUpdateCoordinator,
        device_id: str,
    ) -> None:
        """Initialize panel state sensor."""
        super().__init__(coordinator, device_id)
        self._attr_unique_id = f"{device_id}-panel-state"

    @property
    def native_value(self) -> str:
        """Return the panel state."""
        return self.coordinator.panel_state.value


class NinaWarningSensor(WarningEntity, SensorEntity):
    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self.key = key
        if key == "warning_severity":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["none", *(value.lower() for value in SEVERITIES)]

    @property
    def native_value(self):
        warnings = self.coordinator.data or []
        if self.key == "warning_count":
            return len(warnings)
        if self.key == "warning_headline":
            return warnings[0]["headline"][:255] if warnings else None
        return (
            max(warnings, key=lambda item: SEVERITIES[item["severity"]])["severity"].lower()
            if warnings
            else "none"
        )
