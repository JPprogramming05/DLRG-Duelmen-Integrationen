"""Native annual counters and next-appointment timestamp entities."""

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .const import DOMAIN


class WorkspaceEntity(CoordinatorEntity, SensorEntity):
    _attr_has_entity_name = True
    _unrecorded_attributes = frozenset(
        {"months", "hours", "weekdays", "categories", "providers", "source_status", "next_event"}
    )

    def __init__(self, coordinator, metric):
        super().__init__(coordinator)
        module = coordinator.entry.data["module"]
        self._attr_unique_id = f"{module}_{coordinator.entry.entry_id}_{metric}"
        self._attr_device_info = {
            "identifiers": {(DOMAIN, f"{module}_{coordinator.entry.entry_id}")},
            "name": coordinator.entry.title,
            "manufacturer": "DLRG Dülmen",
            "model": "Jahresstatistik" if module == "statistics" else "Terminanzeige",
        }
        self.metric = metric
        self._attr_translation_key = (
            f"statistics_{metric}" if module == "statistics" else "next_appointment"
        )
        self._attr_icon = "mdi:chart-bar" if module == "statistics" else "mdi:calendar-clock"
        if module == "jet":
            self._attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self):
        data = self.coordinator.data or {}
        if self.coordinator.entry.data["module"] == "statistics":
            return data.get("total" if self.metric == "year" else self.metric, 0)
        event = data.get("next_event")
        return dt_util.parse_datetime(event["start"]) if event else None

    @property
    def extra_state_attributes(self):
        data = dict(self.coordinator.data or {})
        data["metric"] = self.metric
        data["source_available"] = self.coordinator.last_update_success
        return data
