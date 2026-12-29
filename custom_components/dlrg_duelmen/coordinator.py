"""Data coordinator for Samsung Flip Integration."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util
from samsung_mdc import MDC, commands
from samsung_mdc.exceptions import (
    MDCError,
    MDCResponseError,
    MDCTLSAuthFailed,
    MDCTLSRequired,
    NAKError,
)

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry
    from homeassistant.core import HomeAssistant

from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    PanelState,
)
from .mdc_capabilities import LEGACY_COMMANDS, PROBE_COMMANDS, WRITABLE, CapabilityScanner

UNKNOWN_VOLUME = 255


@dataclass
class SamsungMDCState:
    """Collected state from MDC."""

    power: commands.POWER.POWER_STATE
    volume: int | None
    mute: commands.MUTE.MUTE_STATE | None
    input_source: commands.INPUT_SOURCE.INPUT_SOURCE_STATE | None
    manual_lamp: int | None
    color_temperature_hk: int | None
    ticker: tuple[Any, ...]
    device_name: str | None
    serial_number: str | None
    model_name: str | None
    software_version: str | None


class SamsungMDCDevice:
    """Wrapper around samsung_mdc client."""

    def __init__(
        self,
        host: str,
        display_id: int,
        port: int,
        pin: str | None,
        timeout: float,
    ) -> None:
        """Initialize MDC device wrapper."""
        self._logger = logging.getLogger(__name__)
        self._target = (host, port)
        self.display_id = display_id
        self._pin = pin
        self._timeout = timeout
        self._client = MDC(self._target, timeout=timeout, pin=pin)
        self._lock = asyncio.Lock()
        self._status_supported = True
        self.unsupported: set[str] = set()

    async def async_close(self) -> None:
        """Close sockets on unload, timeout and failed setup."""
        async with self._lock:
            await self._close_client()

    async def _close_client(self) -> None:
        # python-samsung-mdc 1.17.0 close() requires a StreamWriter.
        # A failed/cancelled connection or a previous close leaves it as None.
        if self._client.writer is None:
            return
        try:
            async with asyncio.timeout(2):
                await self._client.close()
        except (OSError, TimeoutError):
            self._logger.debug("MDC socket was already closed")

    async def async_set_power(self, state: commands.POWER.POWER_STATE) -> None:
        """Set display power state."""
        await self._call("power", [state])

    async def async_set_volume(self, volume: int) -> None:
        """Set display volume (0-100)."""
        await self._call("volume", [volume])

    async def async_volume_step(self, direction: commands.VOLUME_CHANGE.CHANGE_TO) -> None:
        """Step volume up/down."""
        await self._call("volume_change", [direction])

    async def async_set_mute(self, muted: bool) -> None:  # noqa: FBT001
        """Set mute state."""
        state = commands.MUTE.MUTE_STATE.ON if muted else commands.MUTE.MUTE_STATE.OFF
        await self._call("mute", [state])

    async def async_set_input_source(
        self, source: commands.INPUT_SOURCE.INPUT_SOURCE_STATE
    ) -> None:
        """Set input source."""
        await self._call("input_source", [source])

    async def async_status(self) -> tuple[Any, ...]:
        """Use individual queries if a display rejects combined STATUS."""
        if self._status_supported:
            try:
                status = await self._call("status")
                if len(status) < 4:
                    raise MDCResponseError("Incomplete status response")
                return status
            except NAKError:
                self._status_supported = False
        power = await self._call("power")
        values = []
        for command in ("volume", "mute", "input_source"):
            if command in self.unsupported:
                values.append(None)
                continue
            try:
                values.append((await self._call(command))[0])
            except NAKError:
                self.unsupported.add(command)
                values.append(None)
        return (power[0], *values)

    async def async_query_capability(self, command: str) -> Any:
        """Allow only explicitly enumerated GET commands."""
        if command not in PROBE_COMMANDS:
            raise ValueError("Not a capability query")
        return await self._call(command)

    async def async_set_capability(self, command: str, value: Any) -> None:
        """Write only in response to an explicit entity action."""
        if command not in WRITABLE:
            raise HomeAssistantError("This MDC capability is read-only")
        await self._call(command, [value])

    async def async_manual_lamp(self) -> tuple[int]:
        """Fetch manual lamp level."""
        return await self._call("manual_lamp")

    async def async_set_manual_lamp(self, value: int) -> None:
        """Set manual lamp level."""
        await self._call("manual_lamp", [value])

    async def async_color_temperature(self) -> tuple[int]:
        """Fetch color temperature in hectoKelvin."""
        return await self._call("color_temperature")

    async def async_set_color_temperature(self, value_hk: int) -> None:
        """Set color temperature in hectoKelvin."""
        await self._call("color_temperature", [value_hk])

    async def async_ticker(self) -> tuple[Any, ...]:
        """Fetch ticker configuration."""
        return await self._call("ticker")

    async def async_set_ticker(self, data: list[Any]) -> None:
        """Set ticker configuration."""
        await self._call("ticker", data)

    async def async_device_name(self) -> tuple[Any, ...]:
        """Fetch device name."""
        return await self._call("device_name")

    async def async_serial_number(self) -> tuple[Any, ...]:
        """Fetch serial number."""
        return await self._call("serial_number")

    async def async_model_number(self) -> tuple[Any, ...]:
        """Fetch model number."""
        return await self._call("model_number")

    async def async_model_name(self) -> tuple[Any, ...]:
        """Fetch model name."""
        return await self._call("model_name")

    async def async_software_version(self) -> tuple[Any, ...]:
        """Fetch software version."""
        return await self._call("software_version")

    async def _call(self, command: str, data: list[Any] | None = None) -> Any:
        """Serialize operations. Retry reads; never replay an uncertain write."""
        async with self._lock:
            for attempt in range(2 if data is None else 1):
                try:
                    async with asyncio.timeout(self._timeout + 1):
                        method = getattr(self._client, command)
                        if data is None:
                            return await method(self.display_id)
                        return await method(self.display_id, data)
                except asyncio.CancelledError:
                    await self._reset_client()
                    raise
                except (MDCTLSAuthFailed, MDCTLSRequired) as err:
                    await self._reset_client()
                    if data is not None:
                        raise HomeAssistantError(
                            "MDC authentication failed. Reconfigure the display PIN."
                        ) from err
                    raise
                except NAKError as err:
                    if data is None:
                        raise
                    raise HomeAssistantError(
                        "The display rejected this MDC command. It may be unavailable on this model or input."
                    ) from err
                except (MDCError, OSError, TimeoutError) as err:
                    await self._reset_client()
                    if data is not None:
                        raise HomeAssistantError(
                            "The display did not confirm the command. Check its connection and power state."
                        ) from err
                    if attempt == 1:
                        raise

    async def _reset_client(self) -> None:
        await self._close_client()
        self._client = MDC(self._target, timeout=self._timeout, pin=self._pin)


class SamsungMDCDataUpdateCoordinator(DataUpdateCoordinator[SamsungMDCState]):
    """Coordinator to poll MDC device."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, device: SamsungMDCDevice) -> None:
        """Initialize the update coordinator."""
        raw_interval = entry.options.get(
            CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        update_interval = (
            raw_interval
            if isinstance(raw_interval, timedelta)
            else timedelta(seconds=float(raw_interval))
        )
        self._pending_power_on = False
        self._pending_power_expires: datetime | None = None
        self._last_status_success = False
        self._request_timeout = 20
        self._metadata: dict[str, Any] = {}
        self.capabilities = CapabilityScanner()
        self.legacy_states = dict.fromkeys(LEGACY_COMMANDS, "pending")
        self._legacy_cursor = 0
        super().__init__(
            hass,
            logger=logging.getLogger(__name__),
            name=f"{DOMAIN}-{device.display_id}",
            update_interval=update_interval,
            config_entry=entry,
        )
        self.device = device

    async def _async_update_data(self) -> SamsungMDCState:
        previous = self.data
        try:
            async with asyncio.timeout(self._request_timeout):
                status = await self.device.async_status()
            power, volume, mute, source, *_ = status
            power = commands.POWER.POWER_STATE(power)
            if power not in (commands.POWER.POWER_STATE.ON, commands.POWER.POWER_STATE.OFF):
                raise ValueError("Invalid power state")
        except (MDCTLSAuthFailed, MDCTLSRequired) as err:
            self._last_status_success = False
            raise ConfigEntryAuthFailed("MDC authentication failed. Check the TLS PIN.") from err
        except (MDCError, OSError, TimeoutError, ValueError, IndexError, TypeError) as err:
            self._last_status_success = False
            raise UpdateFailed(f"Cannot read display status: {err}") from err

        self._last_status_success = True
        if power == commands.POWER.POWER_STATE.ON:
            self._clear_pending_power_on()
        state = SamsungMDCState(
            power=power,
            volume=int(volume) if volume is not None and 0 <= volume <= 100 else None,
            mute=mute
            if mute in (commands.MUTE.MUTE_STATE.ON, commands.MUTE.MUTE_STATE.OFF)
            else None,
            input_source=None
            if source == commands.INPUT_SOURCE.INPUT_SOURCE_STATE.NONE
            else source,
            manual_lamp=previous.manual_lamp if previous else None,
            color_temperature_hk=previous.color_temperature_hk if previous else None,
            ticker=previous.ticker if previous else (),
            device_name=self._metadata.get("device_name"),
            serial_number=self._metadata.get("serial_number"),
            model_name=self._metadata.get("model_name"),
            software_version=self._metadata.get("software_version"),
        )
        if power != commands.POWER.POWER_STATE.ON:
            return state
        if previous is not None and (
            previous.input_source != state.input_source or previous.power != state.power
        ):
            self.capabilities.reset_failures()
            for command, status in self.legacy_states.items():
                if status in {"invalid", "rejected"}:
                    self.legacy_states[command] = "pending"
                    self.device.unsupported.discard(command)
        # Optional signage commands must not prevent a Flip from loading.
        try:
            async with asyncio.timeout(self._request_timeout):
                legacy_fields = {
                    "color_temperature": "color_temperature_hk",
                }
                for _ in LEGACY_COMMANDS:
                    command = LEGACY_COMMANDS[self._legacy_cursor]
                    self._legacy_cursor = (self._legacy_cursor + 1) % len(LEGACY_COMMANDS)
                    field = legacy_fields.get(command, command)
                    if (
                        command in self.device.unsupported
                        or command in self._metadata
                        or self.legacy_states.get(command) == "invalid"
                    ):
                        continue
                    try:
                        value = await getattr(self.device, f"async_{command}")()
                    except NAKError:
                        self.device.unsupported.add(command)
                        self.legacy_states[command] = "rejected"
                        continue
                    except (MDCTLSAuthFailed, MDCTLSRequired):
                        raise
                    except (ValueError, TypeError, IndexError):
                        self.legacy_states[command] = "invalid"
                        continue
                    except (MDCError, OSError, TimeoutError):
                        self.legacy_states[command] = "read_error"
                        # Stop this optional batch on network trouble; do not
                        # classify a timeout as a permanently unsupported feature.
                        break
                    value = value if command == "ticker" else _first_value(value)
                    if command == "ticker" and (
                        not isinstance(value, (tuple, list))
                        or len(value) != 14
                        or any(getattr(item, "name", "") == "NONE" for item in value[3:5])
                    ):
                        self.legacy_states[command] = "invalid"
                        continue
                    if command in ("manual_lamp", "color_temperature"):
                        low, high = (0, 100) if command == "manual_lamp" else (28, 168)
                        if not isinstance(value, int) or not low <= value <= high:
                            self.legacy_states[command] = "invalid"
                            continue
                    if command in (
                        "device_name",
                        "serial_number",
                        "model_name",
                        "software_version",
                    ):
                        if not isinstance(value, str) or not value.strip():
                            self.legacy_states[command] = "invalid"
                            continue
                    self.legacy_states[command] = "supported"
                    setattr(state, field, value)
                    if field in ("device_name", "serial_number", "model_name", "software_version"):
                        self._metadata[field] = value
        except TimeoutError:
            self.logger.debug("Optional MDC query budget exceeded")
        except (MDCTLSAuthFailed, MDCTLSRequired) as err:
            raise ConfigEntryAuthFailed("MDC authentication failed") from err
        await self.capabilities.scan(self.device.async_query_capability)
        return state

    @property
    def capability_status(self) -> dict[str, str]:
        """Diagnostic statuses only; no URLs, device names, serials or PINs."""
        return {**self.legacy_states, **self.capabilities.states}

    async def async_rescan_capabilities(self) -> None:
        """Retry all unanswered legacy and extended capability queries."""
        self.capabilities.reset_failures()
        self.device.unsupported.difference_update(LEGACY_COMMANDS)
        self._metadata.clear()
        for command, status in self.legacy_states.items():
            if status != "supported":
                self.legacy_states[command] = "pending"
        await self.async_request_refresh()

    async def async_set_capability(self, command: str, value: Any) -> None:
        """Act only on a discovered control and refresh the actual readback."""
        if (
            self.data is None
            or not self.last_update_success
            or self.data.power != commands.POWER.POWER_STATE.ON
            or self.capabilities.states.get(command) != "supported"
        ):
            raise HomeAssistantError("This display capability is currently unavailable")
        await self.device.async_set_capability(command, value)
        self.capabilities.prioritize(command)
        await self.async_request_refresh()

    def mark_power_on_pending(self, duration_seconds: int = 45) -> None:
        """Mark that a power-on command was sent and wait for confirmation."""
        self._pending_power_on = True
        self._pending_power_expires = dt_util.utcnow() + timedelta(seconds=duration_seconds)

    @property
    def is_power_on_pending(self) -> bool:
        """Return True while a power-on command is pending."""
        return self._pending_power_on_active()

    def _pending_power_on_active(self) -> bool:
        """Return True while power-on is pending and not expired."""
        if not self._pending_power_on:
            return False
        if self._pending_power_expires and dt_util.utcnow() > self._pending_power_expires:
            self._clear_pending_power_on()
            return False
        return True

    def _clear_pending_power_on(self) -> None:
        """Clear pending power-on flag."""
        self._pending_power_on = False
        self._pending_power_expires = None

    @property
    def last_status_success(self) -> bool:
        """Return True when the most recent status poll succeeded."""
        return self._last_status_success

    @property
    def panel_state(self) -> PanelState:
        """Return the current panel state for UI consumption."""
        power_state = self.data.power if self.data is not None else None
        if power_state is None:
            return PanelState.STARTING if self.is_power_on_pending else PanelState.OFF
        if power_state == commands.POWER.POWER_STATE.ON:
            return PanelState.ON
        if self.is_power_on_pending:
            return PanelState.STARTING
        if power_state == commands.POWER.POWER_STATE.OFF:
            return PanelState.OFF
        return PanelState.STARTING


def _first_value(value: Any) -> Any | None:
    """Return first value from MDC response tuples."""
    if isinstance(value, (tuple, list)):
        return value[0] if value else None
    return value
