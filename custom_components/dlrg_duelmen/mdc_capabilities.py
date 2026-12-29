"""Conservative, read-only discovery for optional Samsung MDC functions."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

from samsung_mdc import commands
from samsung_mdc.exceptions import (
    MDCError,
    MDCTimeoutError,
    MDCTLSAuthFailed,
    MDCTLSRequired,
    NAKError,
)

# Put the most useful diagnostics and source first. All commands are GET-capable
# in python-samsung-mdc 1.17.0; never probe by setting a value.
PROBE_COMMANDS = (
    "input_source",
    "error_status",
    "panel_on_time",
    "screen_size",
    "brightness",
    "contrast",
    "energy_saving",
    "picture_mode",
    "sound_mode",
    "network_standby",
    "auto_source_switch",
    "panel_lock",
    "launcher_url_address",
)
ENUM_TYPES = {
    "input_source": commands.INPUT_SOURCE.INPUT_SOURCE_STATE,
    "energy_saving": commands.ENERGY_SAVING.ENERGY_SAVING_STATE,
    "picture_mode": commands.PICTURE_MODE.PICTURE_MODE_STATE,
    "sound_mode": commands.SOUND_MODE.SOUND_MODE_STATE,
    "network_standby": commands.NETWORK_STANDBY.NETWORK_STANDBY_STATE,
    "auto_source_switch": commands.AUTO_SOURCE_SWITCH.AUTO_SOURCE_SWITCH_STATE,
    "panel_lock": commands.PANEL_LOCK.LOCK_STATE,
}
WRITABLE = frozenset(PROBE_COMMANDS) - {
    "error_status",
    "panel_on_time",
    "screen_size",
    "network_standby",
}
LEGACY_COMMANDS = (
    "manual_lamp",
    "color_temperature",
    "ticker",
    "device_name",
    "serial_number",
    "model_name",
    "software_version",
)


def _integer(value: Any, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValueError("Invalid or unsupported MDC value")
    return int(value)


def parse_response(command: str, raw: Any) -> Any:
    """Return a validated reading, not an ACK with an unsupported sentinel."""
    if not isinstance(raw, (tuple, list)) or not raw:
        raise ValueError("Missing MDC response")
    if command == "error_status":
        if len(raw) != 6:
            raise ValueError("Incomplete display status")
        flags = {}
        for index, key in (
            (0, "backlight"),
            (1, "temperature"),
            (2, "brightness_sensor"),
            (3, "input_signal"),
            (5, "fan"),
        ):
            value = raw[index]
            if hasattr(value, "name"):
                flags[key] = value.name.lower()
            elif isinstance(value, int):
                # Field-specific enums differ (e.g. 2 means no fan, not error).
                enum = (
                    commands.ERROR_STATUS.LAMP_ERROR_STATE,
                    commands.ERROR_STATUS.TEMPERATURE_ERROR_STATE,
                    commands.ERROR_STATUS.BRIGHTNESS_SENSOR_ERROR_STATE,
                    commands.ERROR_STATUS.INPUT_SOURCE_ERROR_STATE,
                    None,
                    commands.ERROR_STATUS.FAN_ERROR_STATE,
                )[index]
                try:
                    flags[key] = enum(value).name.lower()
                except ValueError:
                    flags[key] = "unknown"
            else:
                flags[key] = "unknown"
        temperature = raw[4]
        if (
            not isinstance(temperature, int)
            or isinstance(temperature, bool)
            or not 0 <= temperature <= 150
        ):
            temperature = None
        if temperature is None and all(value in ("unknown", "none") for value in flags.values()):
            raise ValueError("No valid display status fields")
        return {"temperature": temperature, "flags": flags}
    value = raw[0]
    if command in ("brightness", "contrast"):
        return _integer(value, 0, 100)
    if command == "screen_size":
        return _integer(value, 1, 254)
    if command == "panel_on_time":
        # The library returns ten-minute units, not hours. Avoid all-ones sentinels.
        value = _integer(value, 0, 10_000_000)
        if value in (0xFFFF, 0xFFFFFF):
            raise ValueError("Unsupported panel on-time sentinel")
        return value
    if command == "launcher_url_address":
        if not isinstance(value, str) or len(value) > 255:
            raise ValueError("Invalid launcher URL")
        return value
    if command in ENUM_TYPES:
        enum_value = ENUM_TYPES[command](value)
        if enum_value.name in ("NONE", "RESERVED_OTHER"):
            raise ValueError("No usable enum state")
        return enum_value
    raise ValueError(f"Unknown probe: {command}")


class CapabilityScanner:
    """Advance through optional GET commands without blocking the basic display state."""

    def __init__(self) -> None:
        self.values: dict[str, Any] = {}
        self.states: dict[str, str] = dict.fromkeys(PROBE_COMMANDS, "pending")
        self.cursor = 0
        self.priority: str | None = None

    def reset_failures(self) -> None:
        """Retry rejected/invalid reads after an explicit scan or source change."""
        for command, state in self.states.items():
            if state != "supported":
                self.states[command] = "pending"

    def prioritize(self, command: str) -> None:
        self.priority = command

    async def scan(
        self,
        read: Callable[[str], Awaitable[Any]],
        *,
        limit: int = 4,
        budget: float = 6.0,
    ) -> None:
        """Read a fair slice; timeouts are retried, rejections are not."""
        loop = asyncio.get_running_loop()
        deadline = loop.time() + budget
        attempted: set[str] = set()
        for _ in range(len(PROBE_COMMANDS) + 1):
            if len(attempted) >= limit or loop.time() >= deadline:
                break
            if self.priority is not None:
                command, self.priority = self.priority, None
            else:
                command = PROBE_COMMANDS[self.cursor]
                self.cursor = (self.cursor + 1) % len(PROBE_COMMANDS)
            if command in attempted or self.states[command] in {"rejected", "invalid"}:
                continue
            attempted.add(command)
            try:
                async with asyncio.timeout(min(3.0, deadline - loop.time())):
                    raw = await read(command)
                self.values[command] = parse_response(command, raw)
                self.states[command] = "supported"
            except (MDCTLSAuthFailed, MDCTLSRequired):
                self.values.pop(command, None)
                self.states[command] = "authentication_error"
                break
            except NAKError:
                self.values.pop(command, None)
                self.states[command] = "rejected"
            except (MDCTimeoutError, TimeoutError, OSError):
                self.values.pop(command, None)
                self.states[command] = "timeout"
            except MDCError:
                self.values.pop(command, None)
                self.states[command] = "read_error"
            except (ValueError, TypeError, IndexError):
                self.values.pop(command, None)
                self.states[command] = "invalid"
