"""Authenticated workspace API and optional sidebar panel."""

import json
from pathlib import Path

import voluptuous as vol
from homeassistant.auth.permissions.const import POLICY_READ
from homeassistant.components import frontend, panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .statistics import settings_of
from .workspace_flow import validate_appointment, validate_statistics

RUNTIMES = "dlrg_duelmen_workspace_runtimes"
SETUP = "dlrg_duelmen_workspace_setup"
PANEL = "dlrg-duelmen"
MODULE_URL = "/dlrg_duelmen/workspace/dlrg-workspace.js"


async def async_setup_workspace(hass):
    if SETUP in hass.data:
        return
    root = Path(__file__).parent
    version = json.loads(await hass.async_add_executor_job((root / "manifest.json").read_text))[
        "version"
    ]
    await hass.http.async_register_static_paths(
        [
            StaticPathConfig(
                "/dlrg_duelmen/workspace/logo.png", str(root / "assets/dlrg-duelmen-logo.png"), True
            )
        ]
    )
    hass.data[SETUP] = {"url": f"{MODULE_URL}?v={version}", "panel": False}
    hass.data.setdefault(RUNTIMES, {})
    for handler in (
        websocket_profiles,
        websocket_report,
        websocket_export,
        websocket_refresh,
        websocket_configure,
    ):
        websocket_api.async_register_command(hass, handler)


async def async_update_panel(hass):
    setup = hass.data.get(SETUP)
    if setup is None:
        return
    wanted = any(
        settings_of(runtime.entry).get("show_panel", True)
        for runtime in hass.data.get(RUNTIMES, {}).values()
    )
    if wanted and not setup["panel"]:
        await panel_custom.async_register_panel(
            hass,
            frontend_url_path=PANEL,
            webcomponent_name="dlrg-workspace-panel",
            sidebar_title="DLRG Dülmen",
            sidebar_icon="mdi:lifebuoy",
            module_url=setup["url"],
        )
        setup["panel"] = True
    elif not wanted and setup["panel"]:
        frontend.async_remove_panel(hass, PANEL)
        setup["panel"] = False


def _profile_entities(hass, entry_id):
    return [
        entity
        for entity in er.async_entries_for_config_entry(er.async_get(hass), entry_id)
        if entity.domain == "sensor" and not entity.disabled_by
    ]


def _allowed(connection, entity_id):
    return connection.user is not None and connection.user.permissions.check_entity(
        entity_id, POLICY_READ
    )


def _runtime(hass, connection, entity_id, module=None):
    entity = er.async_get(hass).async_get(entity_id)
    if entity is None or entity.platform != DOMAIN or not _allowed(connection, entity_id):
        raise ValueError("Entität nicht verfügbar oder keine Berechtigung")
    runtime = hass.data.get(RUNTIMES, {}).get(entity.config_entry_id)
    if runtime is None or (module and runtime.entry.data["module"] != module):
        raise ValueError("Profil ist nicht geladen")
    return runtime


@websocket_api.websocket_command({vol.Required("type"): "dlrg_duelmen/workspace/profiles"})
@websocket_api.async_response
async def websocket_profiles(hass, connection, msg):
    result = []
    for entry_id, runtime in hass.data.get(RUNTIMES, {}).items():
        allowed = [
            entity
            for entity in _profile_entities(hass, entry_id)
            if _allowed(connection, entity.entity_id)
        ]
        if not allowed:
            continue
        entity = next(
            (entity for entity in allowed if entity.unique_id.endswith("_year")), allowed[0]
        )
        settings = settings_of(runtime.entry)
        item = {
            "entry_id": entry_id,
            "entity_id": entity.entity_id,
            "name": runtime.entry.title,
            "module": settings["module"],
            "available": runtime.last_update_success,
        }
        if connection.user.is_admin:
            keys = {
                "show_panel",
                "exclude_probes",
                "probe_terms",
                "category_rules",
                "sources",
                "title_filter",
                "calendar_entity",
                "source_type",
            }
            item["settings"] = {key: value for key, value in settings.items() if key in keys}
            item["has_calendar_url"] = bool(settings.get("ics_url"))
        result.append(item)
    connection.send_result(msg["id"], {"profiles": result})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "dlrg_duelmen/workspace/report",
        vol.Required("entity_id"): str,
        vol.Required("year"): vol.All(vol.Coerce(int), vol.Range(min=1970, max=9999)),
    }
)
@websocket_api.async_response
async def websocket_report(hass, connection, msg):
    try:
        runtime = _runtime(hass, connection, msg["entity_id"], "statistics")
        result = await runtime.async_report(msg["year"])
    except ValueError:
        connection.send_error(
            msg["id"], "not_found", "Statistik nicht verfügbar oder keine Berechtigung"
        )
        return
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command(
    {
        vol.Required("type"): "dlrg_duelmen/workspace/export",
        vol.Required("entity_id"): str,
        vol.Required("year"): vol.All(vol.Coerce(int), vol.Range(min=1970, max=9999)),
    }
)
@websocket_api.async_response
async def websocket_export(hass, connection, msg):
    try:
        runtime = _runtime(hass, connection, msg["entity_id"], "statistics")
        content = await runtime.async_export_csv(msg["year"])
    except ValueError:
        connection.send_error(
            msg["id"], "not_found", "Statistik nicht verfügbar oder keine Berechtigung"
        )
        return
    connection.send_result(
        msg["id"], {"filename": f"dlrg-alarmstatistik-{msg['year']}.csv", "content": content}
    )


@websocket_api.websocket_command(
    {vol.Required("type"): "dlrg_duelmen/workspace/refresh", vol.Required("entity_id"): str}
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_refresh(hass, connection, msg):
    try:
        runtime = _runtime(hass, connection, msg["entity_id"])
        if runtime.entry.data["module"] == "jet":
            runtime.last_fetch = None
        await runtime.async_request_refresh()
    except ValueError:
        connection.send_error(msg["id"], "not_found", "Profil nicht verfügbar")
        return
    connection.send_result(msg["id"], {"success": runtime.last_update_success})


@websocket_api.websocket_command(
    {
        vol.Required("type"): "dlrg_duelmen/workspace/configure",
        vol.Required("entity_id"): str,
        vol.Required("settings"): vol.Schema(
            {
                vol.Optional("show_panel"): bool,
                vol.Optional("exclude_probes"): bool,
                vol.Optional("probe_terms"): str,
                vol.Optional("category_rules"): str,
                vol.Optional("title_filter"): str,
                vol.Optional("ics_url"): str,
                vol.Optional("calendar_entity"): str,
                vol.Optional("sources"): [str],
            }
        ),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def websocket_configure(hass, connection, msg):
    try:
        runtime = _runtime(hass, connection, msg["entity_id"])
        entry = runtime.entry
        fields = (
            {"show_panel", "exclude_probes", "probe_terms", "category_rules", "sources"}
            if entry.data["module"] == "statistics"
            else {"show_panel", "title_filter", "ics_url", "calendar_entity"}
        )
        update = dict(msg["settings"])
        if set(update) - fields:
            raise ValueError
        if update.get("ics_url") == "":
            update.pop("ics_url")
        settings = {**settings_of(entry), **update}
        if entry.data["module"] == "statistics":
            validate_statistics(hass, settings)
        else:
            validate_appointment(hass, settings)
        hass.config_entries.async_update_entry(entry, options={**entry.options, **update})
    except (ValueError, KeyError):
        connection.send_error(
            msg["id"],
            "invalid_settings",
            "Einstellungen prüfen: Quellen, Kalender oder Stichwort-Zuordnungen sind ungültig",
        )
        return
    connection.send_result(msg["id"], {"saved": True})
