"""Set up Samsung Flip Integration through the Home Assistant UI."""

from __future__ import annotations

import asyncio
import logging
import re
from datetime import timedelta
from ipaddress import ip_address
from typing import Any

import voluptuous as vol
from aiohttp import ClientError
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST
from homeassistant.core import callback
from homeassistant.data_entry_flow import AbortFlow
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import selector
from pynina import ApiError
from samsung_mdc.exceptions import MDCError, MDCTLSAuthFailed, MDCTLSRequired, NAKError

from .alarm_flow import AlarmFlowMixin, AlarmOptionsFlow
from .const import (
    CONF_DISPLAY_ID,
    CONF_PIN,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TIMEOUT,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .coordinator import SamsungMDCDevice
from .migration import LEGACY_DOMAIN
from .modules.divera.config_flow import DiveraFlowMixin
from .modules.divera.options_flow import DiveraControlOptionsFlow
from .modules.groupalarm.config_flow import GroupAlarmFlowMixin
from .modules.groupalarm.options_flow import GroupAlarmOptionsFlow
from .warnings import CATEGORIES, SEVERITIES, BBKClient, async_search_regions
from .workspace_flow import NEW_MODULES, WorkspaceFlowMixin, WorkspaceOptionsFlow

_LOGGER = logging.getLogger(__name__)


def _options_schema(defaults: dict[str, Any]) -> vol.Schema:
    interval = defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    if isinstance(interval, timedelta):
        interval = interval.total_seconds()
    return vol.Schema(
        {
            vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
            vol.Required(
                CONF_DISPLAY_ID,
                **({"default": defaults[CONF_DISPLAY_ID]} if CONF_DISPLAY_ID in defaults else {}),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=0,
                    max=254,
                    step=1,
                    mode=selector.NumberSelectorMode.BOX,
                )
            ),
            vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=65535)
            ),
            # Never put an existing secret in form defaults. Omission retains it;
            # an explicitly empty field disables TLS.
            vol.Optional(CONF_PIN): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
            vol.Required(CONF_SCAN_INTERVAL, default=int(interval)): vol.All(
                vol.Coerce(int),
                vol.Range(
                    min=int(MIN_SCAN_INTERVAL.total_seconds()),
                    max=int(MAX_SCAN_INTERVAL.total_seconds()),
                ),
            ),
        }
    )


def _normalized_pin(pin: str | None) -> str | None:
    if pin is None or pin == "":
        return None
    if (
        not isinstance(pin, str)
        or not pin.isascii()
        or not pin.isdigit()
        or not 4 <= len(pin) <= 12
    ):
        raise InvalidPin
    return pin


def _normalize(data: dict[str, Any], current: dict[str, Any] | None = None) -> dict[str, Any]:
    settings = dict(current or {})
    settings.update(data)
    settings[CONF_HOST] = str(settings[CONF_HOST]).strip().lower().rstrip(".")
    if not settings[CONF_HOST] or any(c in settings[CONF_HOST] for c in "/?# \t\r\n"):
        raise InvalidHost
    if ":" in settings[CONF_HOST]:
        try:
            ip_address(settings[CONF_HOST])
        except ValueError as err:
            raise InvalidHost from err
    try:
        display_id = float(settings.get(CONF_DISPLAY_ID, 1))
        if not display_id.is_integer() or not 0 <= display_id <= 254:
            raise InvalidDisplayID
        settings[CONF_DISPLAY_ID] = int(display_id)
    except (TypeError, ValueError, OverflowError) as err:
        raise InvalidDisplayID from err
    settings[CONF_PORT] = int(settings.get(CONF_PORT, DEFAULT_PORT))
    interval = settings.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    settings[CONF_SCAN_INTERVAL] = int(
        interval.total_seconds() if isinstance(interval, timedelta) else interval
    )
    settings[CONF_PIN] = _normalized_pin(settings.get(CONF_PIN))
    return settings


def _current_entry_values(entry: ConfigEntry) -> dict[str, Any]:
    return _normalize({**entry.data, **entry.options})


def _identity(settings: dict[str, Any]) -> str:
    # Preserve the original identity format on the standard MDC port.
    host = settings[CONF_HOST]
    if settings[CONF_PORT] != DEFAULT_PORT:
        host = f"{host}:{settings[CONF_PORT]}"
    return f"{host}-{settings[CONF_DISPLAY_ID]}"


async def _try_connect(host: str, display_id: int, port: int, pin: str | None) -> str:
    device = SamsungMDCDevice(host, display_id, port, pin, DEFAULT_TIMEOUT)
    try:
        await device.async_status()
    except (MDCTLSAuthFailed, MDCTLSRequired) as err:
        raise InvalidAuth from err
    except NAKError as err:
        raise UnsupportedDevice from err
    except (MDCError, OSError, TimeoutError, ValueError, IndexError) as err:
        raise CannotConnect from err
    finally:
        await device.async_close()
    return f"Samsung Flip {host} (ID {display_id})"


async def validate_input(data: dict[str, Any]) -> dict[str, Any]:
    settings = _normalize(data)
    title = await _try_connect(
        settings[CONF_HOST], settings[CONF_DISPLAY_ID], settings[CONF_PORT], settings[CONF_PIN]
    )
    return {"title": title, "settings": settings}


def _error_key(err: Exception) -> tuple[str, str]:
    if isinstance(err, InvalidPin):
        return CONF_PIN, "invalid_pin"
    if isinstance(err, InvalidDisplayID):
        return CONF_DISPLAY_ID, "invalid_display_id"
    if isinstance(err, InvalidHost):
        return CONF_HOST, "invalid_host"
    if isinstance(err, InvalidAuth):
        return "base", "invalid_auth"
    if isinstance(err, UnsupportedDevice):
        return "base", "unsupported_device"
    if isinstance(err, CannotConnect):
        return "base", "cannot_connect"
    _LOGGER.exception("Unexpected Samsung Flip setup error")
    return "base", "unknown"


class SamsungFlipConfigFlow(
    WorkspaceFlowMixin,
    AlarmFlowMixin,
    GroupAlarmFlowMixin,
    DiveraFlowMixin,
    ConfigFlow,
    domain=DOMAIN,
):
    """Configure a local Samsung MDC display."""

    VERSION = 1
    MINOR_VERSION = 1

    def _abort_duplicate(self, settings: dict[str, Any]) -> None:
        for entry in self._async_current_entries(include_ignore=False):
            if entry.entry_id == self.context.get("entry_id"):
                continue
            if entry.data.get("module") in {
                "nina",
                "groupalarm",
                "divera",
                "alarmdisplay",
                "statistics",
                "jet",
            }:
                continue
            current = _current_entry_values(entry)
            if all(
                current[key] == settings[key] for key in (CONF_HOST, CONF_PORT, CONF_DISPLAY_ID)
            ):
                raise AbortFlow("already_configured")

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        # Preserve direct display configuration calls from existing clients.
        if user_input is not None:
            return await self.async_step_display(user_input)
        return await self.async_step_module()

    async def async_step_module(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Choose a function independently of display setup translations."""
        # Explicit labels remain visible even if the client has stale translations.
        german = self.hass.config.language == "de"
        menu = {
            "nina": "Amtliche Warnungen (NINA)" if german else "Official warnings (NINA)",
            "display": "Samsung Flip",
            "groupalarm": "GroupAlarm",
            "divera": "DIVERA 24/7",
            "alarmdisplay": "Alarmdisplay",
            "statistics": "Alarmstatistik" if german else "Alarm statistics",
            "jet": "Terminanzeige / JET" if german else "Appointment tracker / JET",
        }
        if any(
            entry.data.get("module") != "announcements"
            for entry in self.hass.config_entries.async_entries(LEGACY_DOMAIN)
        ):
            menu["legacy_display"] = (
                "Bestehendes Display übernehmen" if german else "Import existing display"
            )
        return self.async_show_menu(step_id="module", menu_options=menu)

    async def async_step_nina(self, user_input=None):
        errors = {}
        if user_input is not None:
            query = str(user_input.get("search", "")).strip()
            if len(query) < 2:
                errors["search"] = "search_too_short"
            else:
                try:
                    self._region_matches = await async_search_regions(self.hass, query)
                except (ApiError, ClientError, TimeoutError, ValueError, KeyError):
                    errors["base"] = "region_lookup_failed"
                else:
                    if not self._region_matches:
                        errors["search"] = "no_location"
                    elif len(self._region_matches) > 50:
                        errors["search"] = "refine_search"
                    else:
                        return await self.async_step_nina_settings()
        return self.async_show_form(
            step_id="nina", data_schema=vol.Schema({vol.Required("search"): str}), errors=errors
        )

    async def async_step_nina_settings(self, user_input=None):
        errors = {}
        matches = getattr(self, "_region_matches", {})
        if not matches:
            return await self.async_step_nina()
        previous = getattr(self, "_warning_entry", None)
        defaults = {**previous.data, **previous.options} if previous else {}
        if user_input is not None:
            try:
                settings = warning_options_schema(defaults)(dict(user_input.get("settings", {})))
                location = user_input["location_name"]
                code = matches[location]
                if re.fullmatch(r"[0-9]{12}", code) is None:
                    raise ValueError("Invalid regional code")
                unique_id = f"nina_{code}"
                await self.async_set_unique_id(unique_id)
                for existing in self._async_current_entries(include_ignore=False):
                    if existing.unique_id == unique_id and (
                        previous is None or existing.entry_id != previous.entry_id
                    ):
                        raise AbortFlow("already_configured")
                data = {
                    "module": "nina",
                    "location_name": location,
                    "region_code": code,
                    **settings,
                }
                async with asyncio.timeout(60):
                    await BBKClient(self.hass, code).async_fetch()
                if previous is not None:
                    return self.async_update_reload_and_abort(
                        previous,
                        data=data,
                        options={},
                        unique_id=unique_id,
                        title=f"NINA {location}",
                    )
                return self.async_create_entry(title=f"NINA {location}", data=data)
            except AbortFlow:
                raise
            except (ClientError, TimeoutError):
                errors["base"] = "warning_fetch_failed"
            except (KeyError, ValueError, TypeError, vol.Invalid):
                errors["base"] = "invalid_warning_settings"
        from homeassistant.data_entry_flow import section

        schema = vol.Schema(
            {
                vol.Required("location_name"): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=list(matches), mode=selector.SelectSelectorMode.DROPDOWN
                    )
                ),
                vol.Required("settings"): section(warning_options_schema(defaults)),
            }
        )
        return self.async_show_form(step_id="nina_settings", data_schema=schema, errors=errors)

    async def async_step_legacy_display(self, user_input=None):
        entries = {
            item.entry_id: item
            for item in self.hass.config_entries.async_entries(LEGACY_DOMAIN)
            if item.data.get("module") != "announcements"
        }
        if not entries:
            return self.async_abort(reason="no_legacy_displays")
        if user_input is not None and user_input.get("legacy_entry_id") in entries:
            old = entries[user_input["legacy_entry_id"]]
            current = _current_entry_values(old)
            await self.async_set_unique_id(old.unique_id or _identity(current))
            self._abort_if_unique_id_configured()
            self._abort_duplicate(current)
            return self.async_create_entry(
                title=old.title,
                data={**old.data, "legacy_entry_id": old.entry_id},
                options=dict(old.options),
            )
        return self.async_show_form(
            step_id="legacy_display",
            data_schema=vol.Schema(
                {
                    vol.Required("legacy_entry_id"): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=[
                                {"value": key, "label": value.title}
                                for key, value in entries.items()
                            ]
                        )
                    )
                }
            ),
        )

    async def async_step_display(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors = {}
        if user_input is not None:
            try:
                settings = _normalize(user_input)
                await self.async_set_unique_id(_identity(settings))
                self._abort_duplicate(settings)
                info = await validate_input(settings)
            except AbortFlow:
                raise
            except HomeAssistantError as err:
                key, error = _error_key(err)
                errors[key] = error
            except (ValueError, KeyError):
                errors["base"] = "invalid_settings"
            except Exception as err:
                key, error = _error_key(err)
                errors[key] = error
            else:
                return self.async_create_entry(title=info["title"], data=info["settings"])
        return self.async_show_form(
            step_id="display", data_schema=_options_schema(user_input or {}), errors=errors
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        current_entry = self.hass.config_entries.async_get_entry(self.context.get("entry_id", ""))
        if current_entry and current_entry.data.get("module") == "groupalarm":
            return await self.async_step_groupalarm_reauth_confirm()
        if current_entry and current_entry.data.get("module") in {
            "divera",
            "alarmdisplay",
            "statistics",
            "jet",
        }:
            return self.async_abort(reason="use_options")
        entry = self.hass.config_entries.async_get_entry(self.context.get("entry_id", ""))
        if entry and entry.data.get("module") == "nina":
            self._warning_entry = entry
            return await self.async_step_nina(user_input)
        return await self._async_edit(user_input, "reconfigure")

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        current_entry = self.hass.config_entries.async_get_entry(self.context.get("entry_id", ""))
        if current_entry and current_entry.data.get("module") == "groupalarm":
            return await self.async_step_groupalarm_reauth_confirm()
        if current_entry and current_entry.data.get("module") in {
            "divera",
            "alarmdisplay",
            "statistics",
            "jet",
        }:
            return self.async_abort(reason="use_options")
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        return await self._async_edit(user_input, "reauth_confirm")

    async def _async_edit(
        self, user_input: dict[str, Any] | None, step_id: str
    ) -> ConfigFlowResult:
        entry = self.hass.config_entries.async_get_entry(self.context.get("entry_id", ""))
        if entry is None:
            return self.async_abort(reason="unknown_entry")

        current = _current_entry_values(entry)
        errors = {}
        if user_input is not None:
            try:
                info = await validate_input(_normalize(user_input, current))
                settings = info["settings"]
                await self.async_set_unique_id(_identity(settings))
                self._abort_duplicate(settings)
            except AbortFlow:
                raise
            except HomeAssistantError as err:
                key, error = _error_key(err)
                errors[key] = error
            except (ValueError, KeyError):
                errors["base"] = "invalid_settings"
            except Exception as err:
                key, error = _error_key(err)
                errors[key] = error
            else:
                return self.async_update_reload_and_abort(
                    entry,
                    unique_id=_identity(settings),
                    title=info["title"],
                    data=settings,
                    options={},
                    reason="reauth_successful"
                    if step_id == "reauth_confirm"
                    else "reconfigure_successful",
                )
        return self.async_show_form(
            step_id=step_id,
            data_schema=_options_schema({**current, **(user_input or {})}),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        if config_entry.data.get("module") in NEW_MODULES:
            return WorkspaceOptionsFlow()
        if config_entry.data.get("module") == "groupalarm":
            return GroupAlarmOptionsFlow()
        if config_entry.data.get("module") == "divera":
            return DiveraControlOptionsFlow(config_entry)
        if config_entry.data.get("module") == "alarmdisplay":
            return AlarmOptionsFlow()
        if config_entry.data.get("module") == "nina":
            return NinaOptionsFlow()
        return SamsungFlipOptionsFlow(config_entry)


class SamsungFlipOptionsFlow(OptionsFlow):
    """Change the polling interval without requiring an online display."""

    def __init__(self, entry: ConfigEntry) -> None:
        self._entry = entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            options = dict(self._entry.options)
            options[CONF_SCAN_INTERVAL] = user_input[CONF_SCAN_INTERVAL]
            return self.async_create_entry(title="", data=options)
        schema = _options_schema(_current_entry_values(self._entry))
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    key: value
                    for key, value in schema.schema.items()
                    if key.schema == CONF_SCAN_INTERVAL
                }
            ),
        )


class CannotConnect(HomeAssistantError):
    """MDC is unreachable or returned an invalid response."""


class InvalidAuth(HomeAssistantError):
    """TLS requires a PIN or rejected the configured PIN."""


class InvalidPin(HomeAssistantError):
    """PIN format is invalid."""


class InvalidHost(HomeAssistantError):
    """A hostname or IP address is required."""


class UnsupportedDevice(HomeAssistantError):
    """The display rejected both MDC status and power queries."""


class InvalidDisplayID(HomeAssistantError):
    """The MDC display ID must be a whole number in the individual device range."""


def warning_options_schema(defaults=None):
    defaults = defaults or {}
    return vol.Schema(
        {
            vol.Required(
                "minimum_severity", default=defaults.get("minimum_severity", "unknown")
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[value.lower() for value in SEVERITIES],
                    translation_key="severity",
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                "sort_order", default=defaults.get("sort_order", "severity")
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=["severity", "newest"],
                    translation_key="sort_order",
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                "categories", default=defaults.get("categories", [])
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=[value.lower() for value in CATEGORIES],
                    multiple=True,
                    translation_key="category",
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
        }
    )


class NinaOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                data = warning_options_schema()(user_input)
            except vol.Invalid:
                errors["base"] = "invalid_warning_settings"
            else:
                return self.async_create_entry(title="", data=data)
        return self.async_show_form(
            step_id="init",
            data_schema=warning_options_schema(
                {**self.config_entry.data, **self.config_entry.options}
            ),
            errors=errors,
        )
