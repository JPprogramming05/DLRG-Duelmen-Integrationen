"""Native entities for the unified alarm display."""

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN


class AlarmEntity(CoordinatorEntity):
    _attr_has_entity_name = True
    _unrecorded_attributes = frozenset({"incidents", "source_status"})

    def __init__(self, coordinator, key):
        super().__init__(coordinator)
        self._attr_unique_id = f"alarmdisplay_{coordinator.entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = {
            "identifiers": {(DOMAIN, f"alarmdisplay_{coordinator.entry.entry_id}")},
            "name": coordinator.entry.title,
            "manufacturer": "DLRG Dülmen",
            "model": "Alarmdisplay",
        }

    @property
    def extra_state_attributes(self):
        return self.coordinator.data


class AlarmBinarySensor(AlarmEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.SAFETY

    def __init__(self, coordinator):
        super().__init__(coordinator, "alarm_active")

    @property
    def available(self):
        data = self.coordinator.data or {}
        return super().available and bool(data.get("all_available") or data.get("incidents"))

    @property
    def is_on(self):
        return bool(self.coordinator.data.get("incidents"))


class AlarmSensor(AlarmEntity, SensorEntity):
    def __init__(self, coordinator, key):
        super().__init__(coordinator, key)
        self.key = key
        self._attr_icon = "mdi:alarm-light-outline"
        if key == "alarm_status":
            self._attr_device_class = SensorDeviceClass.ENUM
            self._attr_options = ["active", "idle", "partial", "unavailable"]

    @property
    def native_value(self):
        data = self.coordinator.data
        alarms = data.get("incidents", [])
        if self.key == "alarm_status":
            return data["status"]
        if self.key == "alarm_count":
            return len(alarms)
        field = self.key.removeprefix("alarm_")
        return str(alarms[0].get(field, ""))[:255] if alarms else None
