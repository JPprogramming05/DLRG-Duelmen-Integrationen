"""Configure the sources of an alarm display without YAML."""

import uuid

import voluptuous as vol
from homeassistant.config_entries import OptionsFlow
from homeassistant.helpers.selector import SelectSelector, SelectSelectorConfig, SelectSelectorMode

from .const import DOMAIN


def source_schema(hass, defaults=None):
    defaults = defaults or {}
    entries = [
        e
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.data.get("module") in {"groupalarm", "divera"}
    ]
    options = [
        {
            "value": e.entry_id,
            "label": f"{e.title} ({'GroupAlarm' if e.data['module'] == 'groupalarm' else 'DIVERA'})",
        }
        for e in entries
    ]
    return vol.Schema(
        {
            vol.Required("name", default=defaults.get("name", "Alarmdisplay")): str,
            vol.Required("sources", default=defaults.get("sources", [])): SelectSelector(
                SelectSelectorConfig(
                    options=options, multiple=True, mode=SelectSelectorMode.DROPDOWN
                )
            ),
        }
    )


def valid_sources(hass, sources):
    if not sources:
        return False
    return all(
        (entry := hass.config_entries.async_get_entry(item)) is not None
        and entry.domain == DOMAIN
        and entry.data.get("module") in {"groupalarm", "divera"}
        for item in sources
    )


class AlarmFlowMixin:
    async def async_step_alarmdisplay(self, user_input=None):
        if not any(
            e.data.get("module") in {"groupalarm", "divera"}
            for e in self.hass.config_entries.async_entries(DOMAIN)
        ):
            return self.async_abort(reason="no_alarm_sources")
        errors = {}
        if user_input is not None:
            if (
                valid_sources(self.hass, user_input.get("sources"))
                and str(user_input.get("name", "")).strip()
            ):
                await self.async_set_unique_id(f"alarmdisplay_{uuid.uuid4().hex}")
                return self.async_create_entry(
                    title=user_input["name"].strip(),
                    data={
                        "module": "alarmdisplay",
                        "sources": list(dict.fromkeys(user_input["sources"])),
                    },
                )
            errors["base"] = "invalid_alarm_sources"
        return self.async_show_form(
            step_id="alarmdisplay", data_schema=source_schema(self.hass, user_input), errors=errors
        )


class AlarmOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input=None):
        return await self.async_step_alarmdisplay(user_input)

    async def async_step_alarmdisplay(self, user_input=None):
        errors = {}
        if user_input is not None:
            if (
                valid_sources(self.hass, user_input.get("sources"))
                and str(user_input.get("name", "")).strip()
            ):
                self.hass.config_entries.async_update_entry(
                    self.config_entry, title=user_input["name"].strip()
                )
                return self.async_create_entry(
                    title="", data={"sources": list(dict.fromkeys(user_input["sources"]))}
                )
            errors["base"] = "invalid_alarm_sources"
        defaults = {
            **self.config_entry.data,
            **self.config_entry.options,
            "name": self.config_entry.title,
        }
        return self.async_show_form(
            step_id="alarmdisplay",
            data_schema=source_schema(self.hass, user_input or defaults),
            errors=errors,
        )
