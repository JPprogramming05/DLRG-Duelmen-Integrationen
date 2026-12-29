"""HA entities for positively identified optional Samsung MDC capabilities."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from urllib.parse import urlsplit

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.select import SelectEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.components.switch import SwitchEntity
from homeassistant.components.text import TextEntity
from homeassistant.const import UnitOfTemperature, UnitOfTime
from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity import EntityCategory
from samsung_mdc import commands

from .entity import SamsungMDCEntity
from .mdc_capabilities import ENUM_TYPES


def async_add_discovered(entry, async_add_entities, entities: dict[str, tuple[Callable, Callable]]):
    """Add an entity exactly once, when an actual read confirms support.

    Keep listening after setup: a display can be off at startup or take several
    polling cycles to answer. Existing registry entries are never deleted.
    """
    coordinator = entry.runtime_data.coordinator
    added: set[str] = set()

    @callback
    def discover() -> None:
        new = []
        for key, (supported, factory) in entities.items():
            if key not in added and supported():
                new.append(factory())
                added.add(key)
        if new:
            async_add_entities(new)

    entry.async_on_unload(coordinator.async_add_listener(discover))
    discover()


class MDCCapabilityEntity(SamsungMDCEntity):
    """Common verified entity; unavailable rather than stale when the panel is off."""

    def __init__(self, runtime, key: str, command: str | None = None) -> None:
        super().__init__(runtime.coordinator, runtime.device_id)
        self.command = command or key
        self._attr_translation_key = f"mdc_{key}"
        self._attr_unique_id = f"{runtime.device_id}-mdc-{key}"

    @property
    def reading(self) -> Any:
        return self.coordinator.capabilities.values.get(self.command)

    @property
    def available(self) -> bool:
        return (
            super().available
            and self.coordinator.data.power == commands.POWER.POWER_STATE.ON
            and self.reading is not None
        )

    async def set_reading(self, value: Any) -> None:
        await self.coordinator.async_set_capability(self.command, value)


class MDCMetric(MDCCapabilityEntity, SensorEntity):
    """Sensor for actual display readings, not estimated performance."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, runtime, key: str, command: str) -> None:
        super().__init__(runtime, key, command)
        self.key = key
        if key == "temperature":
            self._attr_device_class = SensorDeviceClass.TEMPERATURE
            self._attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS
            self._attr_icon = "mdi:thermometer"
        elif key == "panel_hours":
            self._attr_device_class = SensorDeviceClass.DURATION
            self._attr_native_unit_of_measurement = UnitOfTime.HOURS
            self._attr_icon = "mdi:clock-outline"
        elif key == "screen_size":
            self._attr_native_unit_of_measurement = "in"
            self._attr_icon = "mdi:monitor"
        else:
            self._attr_icon = "mdi:monitor-dashboard"

    @property
    def available(self) -> bool:
        return super().available and self.native_value is not None

    @property
    def native_value(self) -> Any:
        value = self.reading
        if value is None:
            return None
        if self.key == "temperature":
            return value["temperature"]
        if self.key == "panel_hours":
            return round(value / 6, 2)
        if self.key == "hardware_status":
            flags = [state for key, state in value["flags"].items() if key != "input_signal"]
            if "error" in flags:
                return "error"
            if "normal" in flags:
                return "normal"
            return "unknown"
        if self.key == "network_standby":
            return value.name.lower()
        return value

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self.key == "hardware_status" and self.reading is not None:
            return self.reading["flags"]
        return {}


class MDCMetadata(SamsungMDCEntity, SensorEntity):
    """Late-discovered firmware and model metadata also update device info."""

    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, runtime, key: str) -> None:
        super().__init__(runtime.coordinator, runtime.device_id)
        self.key = key
        self._attr_translation_key = f"mdc_{key}"
        self._attr_unique_id = f"{runtime.device_id}-mdc-{key}"

    @property
    def native_value(self) -> str | None:
        return getattr(self.coordinator.data, self.key, None)


class MDCDiscoveryStatus(SamsungMDCEntity, SensorEntity):
    """Count of confirmed GET commands; details never expose queried values."""

    _attr_translation_key = "mdc_discovered"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:feature-search-outline"

    def __init__(self, runtime) -> None:
        super().__init__(runtime.coordinator, runtime.device_id)
        self._attr_unique_id = f"{runtime.device_id}-mdc-discovered"

    @property
    def native_value(self) -> int:
        return sum(status == "supported" for status in self.coordinator.capability_status.values())

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {"commands": self.coordinator.capability_status}


class MDCNumber(MDCCapabilityEntity, NumberEntity):
    """Picture control whose current value was read successfully."""

    _attr_native_min_value = 0
    _attr_native_max_value = 100
    _attr_native_step = 1
    _attr_mode = NumberMode.SLIDER
    _attr_native_unit_of_measurement = "%"

    @property
    def native_value(self) -> int | None:
        return self.reading

    async def async_set_native_value(self, value: float) -> None:
        if not 0 <= value <= 100:
            raise ServiceValidationError("Value must be between 0 and 100")
        await self.set_reading(int(value))


class MDCSelect(MDCCapabilityEntity, SelectEntity):
    """Choose documented enum candidates; the display may reject individual options."""

    def __init__(self, runtime, command: str) -> None:
        super().__init__(runtime, command)
        enum = ENUM_TYPES[command]
        if command == "input_source":
            from .media_player import SUPPORTED_SOURCES

            self._options = {label: item for item, label in SUPPORTED_SOURCES.items()}
        else:
            self._options = {
                item.name.lower().replace("_", " "): item
                for item in enum
                if item.name not in ("NONE", "RESERVED_OTHER")
            }

    @property
    def current_option(self) -> str | None:
        value = self.reading
        if value is None:
            return None
        return next(
            (label for label, item in self._options.items() if item == value),
            value.name.lower().replace("_", " "),
        )

    @property
    def options(self) -> list[str]:
        values = list(self._options)
        current = self.current_option
        if current is not None and current not in values:
            values.append(current)
        return values

    async def async_select_option(self, option: str) -> None:
        if option not in self._options:
            if option == self.current_option:
                return
            raise ServiceValidationError("This setting is not a writable MDC option")
        await self.set_reading(self._options[option])


class MDCSwitch(MDCCapabilityEntity, SwitchEntity):
    """Explicit write only; panel lock is opt-in to avoid accidental local lockout."""

    def __init__(self, runtime, command: str) -> None:
        super().__init__(runtime, command)
        self._attr_entity_registry_enabled_default = command != "panel_lock"

    @property
    def is_on(self) -> bool | None:
        return None if self.reading is None else self.reading.name == "ON"

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.set_reading(ENUM_TYPES[self.command].ON)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.set_reading(ENUM_TYPES[self.command].OFF)


class MDCLauncherURL(MDCCapabilityEntity, TextEntity):
    """Optional launcher setting; does not launch a browser or prove browser support."""

    _attr_entity_registry_enabled_default = False
    _attr_min_length = 1
    _attr_max_length = 255

    def __init__(self, runtime) -> None:
        super().__init__(runtime, "launcher_url", "launcher_url_address")

    @property
    def native_value(self) -> str | None:
        return self.reading

    async def async_set_value(self, value: str) -> None:
        try:
            url = urlsplit(value)
            valid = (
                url.scheme in {"http", "https"}
                and url.hostname
                and not url.username
                and not url.password
                and 1 <= len(value) <= 255
            )
        except ValueError:
            valid = False
        if not valid:
            raise ServiceValidationError("Use an HTTP(S) URL without embedded credentials")
        await self.set_reading(value)


def confirmed(runtime, command: str) -> bool:
    return command in runtime.coordinator.capabilities.values


def legacy_confirmed(runtime, command: str) -> bool:
    return runtime.coordinator.legacy_states.get(command) == "supported"


def detected_sensors(runtime) -> dict:
    return {
        "model_name": (
            lambda: legacy_confirmed(runtime, "model_name"),
            lambda: MDCMetadata(runtime, "model_name"),
        ),
        "software_version": (
            lambda: legacy_confirmed(runtime, "software_version"),
            lambda: MDCMetadata(runtime, "software_version"),
        ),
        "temperature": (
            lambda: (
                confirmed(runtime, "error_status")
                and runtime.coordinator.capabilities.values["error_status"]["temperature"]
                is not None
            ),
            lambda: MDCMetric(runtime, "temperature", "error_status"),
        ),
        "hardware_status": (
            lambda: confirmed(runtime, "error_status"),
            lambda: MDCMetric(runtime, "hardware_status", "error_status"),
        ),
        "panel_hours": (
            lambda: confirmed(runtime, "panel_on_time"),
            lambda: MDCMetric(runtime, "panel_hours", "panel_on_time"),
        ),
        "screen_size": (
            lambda: confirmed(runtime, "screen_size"),
            lambda: MDCMetric(runtime, "screen_size", "screen_size"),
        ),
        "network_standby": (
            lambda: confirmed(runtime, "network_standby"),
            lambda: MDCMetric(runtime, "network_standby", "network_standby"),
        ),
    }
