"""UI setup and options for annual statistics and read-only appointment tracking."""

import uuid

import voluptuous as vol
from homeassistant.config_entries import OptionsFlow
from homeassistant.helpers import selector

from .alarm_flow import valid_sources
from .appointments import AppointmentReader, normalized_url
from .const import DOMAIN
from .statistics import DEFAULT_CATEGORY_RULES, DEFAULT_PROBE_TERMS, category_rules, settings_of

NEW_MODULES = {"statistics", "jet"}
TEXT = selector.TextSelector()
MULTILINE = selector.TextSelector(selector.TextSelectorConfig(multiline=True))
SECRET = selector.TextSelector(selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD))


def statistics_schema(hass, defaults=None, with_name=True):
    defaults = defaults or {}
    options = [
        {"value": entry.entry_id, "label": f"{entry.title} ({entry.data['module']})"}
        for entry in hass.config_entries.async_entries(DOMAIN)
        if entry.data.get("module") in {"groupalarm", "divera"}
    ]
    fields = {
        vol.Required("sources", default=defaults.get("sources", [])): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=options, multiple=True, mode=selector.SelectSelectorMode.DROPDOWN
            )
        ),
        vol.Required("exclude_probes", default=defaults.get("exclude_probes", True)): bool,
        vol.Required(
            "probe_terms", default=defaults.get("probe_terms", DEFAULT_PROBE_TERMS)
        ): MULTILINE,
        vol.Required(
            "category_rules", default=defaults.get("category_rules", DEFAULT_CATEGORY_RULES)
        ): MULTILINE,
        vol.Required("show_panel", default=defaults.get("show_panel", True)): bool,
    }
    if with_name:
        fields = {
            vol.Required("name", default=defaults.get("name", "Alarmstatistik")): TEXT,
            **fields,
        }
    return vol.Schema(fields)


def appointment_schema(hass, source_type, defaults=None, with_name=True):
    defaults = defaults or {}
    fields = {
        vol.Required("title_filter", default=defaults.get("title_filter", "JET")): TEXT,
        vol.Required("show_panel", default=defaults.get("show_panel", True)): bool,
    }
    if source_type == "calendar":
        fields = {
            vol.Required(
                "calendar_entity",
                **(
                    {"default": defaults["calendar_entity"]}
                    if defaults.get("calendar_entity")
                    else {}
                ),
            ): selector.EntitySelector(selector.EntitySelectorConfig(domain="calendar")),
            **fields,
        }
    else:
        # Never disclose a stored signed calendar URL in options or API responses.
        fields = {
            vol.Optional("ics_url") if defaults.get("ics_url") else vol.Required("ics_url"): SECRET,
            **fields,
        }
    if with_name:
        fields = {vol.Required("name", default=defaults.get("name", "JET Termine")): TEXT, **fields}
    return vol.Schema(fields)


def validate_statistics(hass, settings):
    if not valid_sources(hass, settings.get("sources")):
        raise ValueError("Invalid sources")
    category_rules(settings.get("category_rules", DEFAULT_CATEGORY_RULES))
    if (
        len(settings.get("probe_terms", "")) > 4000
        or len(settings.get("category_rules", "")) > 8000
    ):
        raise ValueError("Too many rules")
    return settings


def validate_appointment(hass, settings):
    if settings["source_type"] == "ical":
        settings["ics_url"] = normalized_url(settings["ics_url"])
    else:
        entity_id = settings["calendar_entity"]
        if not entity_id.startswith("calendar.") or hass.states.get(entity_id) is None:
            raise ValueError("Invalid calendar entity")
    if len(settings.get("title_filter", "")) > 1000:
        raise ValueError("Filter too long")
    return settings


class WorkspaceFlowMixin:
    async def async_step_statistics(self, user_input=None):
        if not any(
            entry.data.get("module") in {"groupalarm", "divera"}
            for entry in self.hass.config_entries.async_entries(DOMAIN)
        ):
            return self.async_abort(reason="no_alarm_sources")
        errors = {}
        if user_input is not None:
            try:
                settings = validate_statistics(self.hass, dict(user_input))
                name = settings.pop("name").strip()
                if not name:
                    raise ValueError
            except (ValueError, KeyError):
                errors["base"] = "invalid_statistics"
            else:
                await self.async_set_unique_id(f"statistics_{uuid.uuid4().hex}")
                return self.async_create_entry(
                    title=name, data={"module": "statistics", **settings}
                )
        return self.async_show_form(
            step_id="statistics",
            data_schema=statistics_schema(self.hass, user_input),
            errors=errors,
        )

    async def async_step_jet(self, user_input=None):
        german = self.hass.config.language == "de"
        return self.async_show_menu(
            step_id="jet",
            menu_options={
                "jet_calendar": "Vorhandener HA-Kalender" if german else "Existing HA calendar",
                "jet_ical": "iCal-Kalenderlink" if german else "iCal subscription",
            },
        )

    async def async_step_jet_calendar(self, user_input=None):
        return await self._async_appointment_form("calendar", user_input)

    async def async_step_jet_ical(self, user_input=None):
        return await self._async_appointment_form("ical", user_input)

    async def _async_appointment_form(self, source_type, user_input):
        errors = {}
        if user_input is not None:
            try:
                settings = validate_appointment(
                    self.hass, {**user_input, "source_type": source_type}
                )
                name = settings.pop("name").strip()
                if not name:
                    raise ValueError
                await AppointmentReader(self.hass, settings).async_read()
            except Exception:
                errors["base"] = "calendar_read_failed"
            else:
                await self.async_set_unique_id(f"jet_{uuid.uuid4().hex}")
                return self.async_create_entry(title=name, data={"module": "jet", **settings})
        defaults = {k: v for k, v in (user_input or {}).items() if k != "ics_url"}
        return self.async_show_form(
            step_id=f"jet_{source_type}",
            data_schema=appointment_schema(self.hass, source_type, defaults),
            errors=errors,
        )


class WorkspaceOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input=None):
        entry = self.config_entry
        defaults = settings_of(entry)
        errors = {}
        module = entry.data["module"]
        if user_input is not None:
            try:
                settings = {**defaults, **user_input}
                if module == "statistics":
                    validate_statistics(self.hass, settings)
                else:
                    if not user_input.get("ics_url"):
                        settings["ics_url"] = defaults.get("ics_url", "")
                    validate_appointment(self.hass, settings)
                    await AppointmentReader(self.hass, settings).async_read()
            except Exception:
                errors["base"] = (
                    "invalid_statistics" if module == "statistics" else "calendar_read_failed"
                )
            else:
                return self.async_create_entry(
                    title="",
                    data={k: v for k, v in settings.items() if k not in {"module", "name"}},
                )
        schema = (
            statistics_schema(self.hass, defaults, False)
            if module == "statistics"
            else appointment_schema(self.hass, defaults["source_type"], defaults, False)
        )
        return self.async_show_form(
            step_id="statistics_options"
            if module == "statistics"
            else f"jet_{defaults['source_type']}",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_statistics_options(self, user_input=None):
        return await self.async_step_init(user_input)

    async def async_step_jet_calendar(self, user_input=None):
        return await self.async_step_init(user_input)

    async def async_step_jet_ical(self, user_input=None):
        return await self.async_step_init(user_input)
