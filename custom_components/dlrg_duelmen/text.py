"""Optional ticker text for displays that support MDC ticker commands."""

from __future__ import annotations

from datetime import time
from typing import TYPE_CHECKING, Any

from homeassistant.components.text import TextEntity
from homeassistant.exceptions import HomeAssistantError
from samsung_mdc.exceptions import MDCError, MDCTLSAuthFailed, MDCTLSRequired

from .entity import SamsungMDCEntity
from .mdc_entities import MDCLauncherURL, async_add_discovered, confirmed, legacy_confirmed

if TYPE_CHECKING:
    from homeassistant.core import HomeAssistant
    from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

    from . import SamsungTVMDCConfigEntry
    from .coordinator import SamsungMDCDataUpdateCoordinator, SamsungMDCDevice

TICKER_FIELD_COUNT = 14


async def async_setup_entry(
    _hass: HomeAssistant,
    entry: SamsungTVMDCConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    runtime = entry.runtime_data
    async_add_discovered(
        entry,
        async_add_entities,
        {
            "ticker": (
                lambda: legacy_confirmed(runtime, "ticker"),
                lambda: SamsungMDCTickerMessageText(
                    runtime.coordinator, runtime.device_id, runtime.device
                ),
            ),
            "launcher_url": (
                lambda: confirmed(runtime, "launcher_url_address"),
                lambda: MDCLauncherURL(runtime),
            ),
        },
    )


class SamsungMDCTickerMessageText(SamsungMDCEntity, TextEntity):
    """Text entity to update ticker message."""

    _attr_translation_key = "ticker_message"
    _attr_min_length = 0
    _attr_max_length = 300

    def __init__(
        self,
        coordinator: SamsungMDCDataUpdateCoordinator,
        device_id: str,
        device: SamsungMDCDevice,
    ) -> None:
        """Initialize ticker message text entity."""
        super().__init__(coordinator, device_id)
        self._device = device
        self._attr_unique_id = f"{device_id}-ticker-message"

    @property
    def available(self) -> bool:
        return (
            super().available
            and self.coordinator.panel_state.value == "on"
            and self.coordinator.legacy_states["ticker"] == "supported"
            and len(self.coordinator.data.ticker) == TICKER_FIELD_COUNT
        )

    @property
    def native_value(self) -> str | None:
        """Return current ticker message."""
        ticker = self.coordinator.data.ticker
        if not ticker:
            return None
        return str(ticker[-1])

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose ticker configuration details."""
        ticker = self.coordinator.data.ticker
        if not ticker:
            return {
                "enabled": None,
                "start_time": None,
                "end_time": None,
                "position_horizontal": None,
                "position_vertical": None,
                "motion_enabled": None,
                "motion_direction": None,
                "motion_speed": None,
                "font_size": None,
                "foreground_color": None,
                "background_color": None,
                "foreground_opacity": None,
                "background_opacity": None,
                "message_length": None,
            }

        (
            on_off,
            start_time,
            end_time,
            pos_horiz,
            pos_verti,
            motion_on,
            motion_dir,
            motion_speed,
            font_size,
            foreground_color,
            background_color,
            foreground_opacity,
            background_opacity,
            message,
        ) = ticker

        def _enum_value(value: Any) -> Any:
            return value.name.lower() if hasattr(value, "name") else value

        def _time_value(value: Any) -> Any:
            if isinstance(value, time):
                return value.strftime("%H:%M")
            return value

        return {
            "enabled": bool(on_off),
            "start_time": _time_value(start_time),
            "end_time": _time_value(end_time),
            "position_horizontal": _enum_value(pos_horiz),
            "position_vertical": _enum_value(pos_verti),
            "motion_enabled": bool(motion_on),
            "motion_direction": _enum_value(motion_dir),
            "motion_speed": _enum_value(motion_speed),
            "font_size": _enum_value(font_size),
            "foreground_color": _enum_value(foreground_color),
            "background_color": _enum_value(background_color),
            "foreground_opacity": _enum_value(foreground_opacity),
            "background_opacity": _enum_value(background_opacity),
            "message_length": len(str(message)),
        }

    async def async_set_value(self, value: str) -> None:
        """Update ticker message while preserving existing ticker config."""
        ticker = self.coordinator.data.ticker
        if not ticker:
            try:
                ticker = await self._device.async_ticker()
            except (MDCError, MDCTLSAuthFailed, MDCTLSRequired, OSError, TimeoutError) as err:
                raise HomeAssistantError("Ticker is unavailable on this display") from err
        data = list(ticker)
        if len(data) != TICKER_FIELD_COUNT:
            raise HomeAssistantError("The display returned incomplete ticker settings")
        data[13] = value
        await self._device.async_set_ticker(data)
        await self.coordinator.async_request_refresh()
