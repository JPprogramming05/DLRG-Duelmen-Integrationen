"""Exercise options through HA's real manager, including returned step routing."""

from copy import deepcopy
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dlrg_duelmen.const import DOMAIN


def add_entry(hass, title, data, **kwargs):
    entry = MockConfigEntry(
        domain=DOMAIN, title=title, data=data, version=1, minor_version=1, **kwargs
    )
    entry.add_to_hass(hass)
    return entry


def alarm_sources(hass):
    groupalarm = add_entry(
        hass,
        "GroupAlarm",
        {"module": "groupalarm", "api_token": "test-token", "hub_name": "Test"},
        options={"organizations": [42]},
    )
    divera = add_entry(
        hass,
        "DIVERA",
        {
            "module": "divera",
            "cluster_id": "7",
            "cluster_name": "Test",
            "user_cluster_relations": {"123": {"username": "Test", "accesskey": "test-key"}},
        },
    )
    return groupalarm, divera


async def test_alarm_options_opens_and_saves_existing_profile_without_recreating_it(hass):
    groupalarm, divera = alarm_sources(hass)
    entry = add_entry(
        hass,
        "Alarmdisplay",
        {"module": "alarmdisplay", "sources": [groupalarm.entry_id]},
        options={"sources": [divera.entry_id]},
        unique_id="alarmdisplay_existing",
    )
    identity = (entry.entry_id, entry.unique_id, deepcopy(dict(entry.data)))
    device = dr.async_get(hass).async_get_or_create(
        config_entry_id=entry.entry_id, identifiers={(DOMAIN, f"alarmdisplay_{entry.entry_id}")}
    )

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form" and result["step_id"] == "alarmdisplay"
    fields = {key.schema: key for key in result["data_schema"].schema}
    assert fields["name"].default() == "Alarmdisplay"
    assert fields["sources"].default() == [divera.entry_id]

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "name": "  Alarmdisplay Halle  ",
            "sources": [groupalarm.entry_id, divera.entry_id, groupalarm.entry_id],
        },
    )
    assert result["type"] == "create_entry"
    assert entry.title == "Alarmdisplay Halle"
    assert entry.options["sources"] == [groupalarm.entry_id, divera.entry_id]
    assert (entry.entry_id, entry.unique_id, entry.data) == identity
    assert dr.async_get(hass).async_get(device.id) is not None


@pytest.mark.parametrize(
    "name,selected",
    [("", "valid"), ("   ", "valid"), ("Alarmdisplay", "empty"), ("Alarmdisplay", "removed")],
)
async def test_alarm_options_invalid_input_stays_in_editable_form(hass, name, selected):
    groupalarm, divera = alarm_sources(hass)
    entry = add_entry(
        hass,
        "Alarmdisplay",
        {"module": "alarmdisplay", "sources": [groupalarm.entry_id]},
        unique_id="existing",
    )
    original = deepcopy(dict(entry.data))
    result = await hass.config_entries.options.async_init(entry.entry_id)
    sources = [] if selected == "empty" else [groupalarm.entry_id]
    if selected == "removed":
        # The source was selectable when the form opened, then removed elsewhere.
        await hass.config_entries.async_remove(groupalarm.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": name, "sources": sources}
    )
    assert result["type"] == "form" and result["step_id"] == "alarmdisplay"
    assert result["errors"] == {"base": "invalid_alarm_sources"}
    assert entry.data == original and entry.title == "Alarmdisplay" and not entry.options
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"name": "Alarmdisplay", "sources": [divera.entry_id]}
    )
    assert result["type"] == "create_entry"


@pytest.mark.parametrize(
    "module,expected",
    [
        ("display", "init"),
        ("nina", "init"),
        ("groupalarm", "groupalarm_init"),
        ("divera_cluster", "divera_cluster_settings"),
        ("divera_user", "divera_user_api_key"),
        ("alarmdisplay", "alarmdisplay"),
        ("statistics", "statistics_options"),
        ("jet_calendar", "jet_calendar"),
        ("jet_ical", "jet_ical"),
    ],
)
async def test_every_options_module_has_a_real_handler_for_its_returned_steps(
    hass, module, expected
):
    groupalarm, divera = alarm_sources(hass)
    if module == "groupalarm":
        entry = groupalarm
    elif module.startswith("divera"):
        entry = divera
    else:
        data = {
            "display": {"host": "10.0.0.1", "display_id": 1, "port": 1515},
            "nina": {"module": "nina", "location_name": "Test", "region_code": "055580000000"},
            "alarmdisplay": {"module": "alarmdisplay", "sources": [groupalarm.entry_id]},
            "statistics": {"module": "statistics", "sources": [groupalarm.entry_id]},
            "jet_calendar": {
                "module": "jet",
                "source_type": "calendar",
                "calendar_entity": "calendar.test",
                "title_filter": "JET",
            },
            "jet_ical": {
                "module": "jet",
                "source_type": "ical",
                "ics_url": "https://example.test/calendar",
                "title_filter": "JET",
            },
        }[module]
        entry = add_entry(hass, module, data)
    hass.states.async_set("calendar.test", "off")
    with patch(
        "custom_components.dlrg_duelmen.modules.groupalarm.api.GroupAlarmAPI.get_organizations",
        new=AsyncMock(return_value=[{"id": 42, "name": "Test"}]),
    ):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        if module.startswith("divera"):
            assert result["type"] == "menu" and result["step_id"] == "divera_init"
            choice = (
                "divera_cluster_settings" if module == "divera_cluster" else "divera_user_select"
            )
            result = await hass.config_entries.options.async_configure(
                result["flow_id"], {"next_step_id": choice}
            )
            if module == "divera_user":
                result = await hass.config_entries.options.async_configure(
                    result["flow_id"], {"ucr_id": "123"}
                )
    assert result["type"] == "form" and result["step_id"] == expected
