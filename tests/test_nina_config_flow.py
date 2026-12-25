"""Exercise the full native location/filter flow, including options and relocation."""

from unittest.mock import AsyncMock, patch

import pytest
from aiohttp import ClientConnectionError
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.translation import async_get_translations
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dlrg_duelmen.const import DOMAIN

MATCHES = {"Dülmen (Coesfeld)": "055580000000"}
SETTINGS = {"minimum_severity": "unknown", "sort_order": "severity", "categories": []}


async def start(hass):
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert "announcements" not in menu["menu_options"]
    assert menu["menu_options"]["nina"]
    return await hass.config_entries.flow.async_configure(menu["flow_id"], {"next_step_id": "nina"})


async def test_location_flow_creates_real_warning_entities_without_display(hass):
    with (
        patch(
            "custom_components.dlrg_duelmen.config_flow.async_search_regions",
            new=AsyncMock(return_value=MATCHES),
        ),
        patch(
            "custom_components.dlrg_duelmen.warnings.BBKClient.async_fetch",
            new=AsyncMock(return_value=[]),
        ),
        patch("custom_components.dlrg_duelmen.SamsungMDCDevice") as display,
    ):
        form = await start(hass)
        selection = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"search": "Dülmen"}
        )
        assert selection["step_id"] == "nina_settings"
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"location_name": "Dülmen (Coesfeld)", "settings": SETTINGS}
        )
        await hass.async_block_till_done()
        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"]["region_code"] == "055580000000"
        assert result["result"].unique_id == "nina_055580000000"
        assert result["result"].runtime_data.data == []
        display.assert_not_called()
        await hass.config_entries.async_unload(result["result"].entry_id)


@pytest.mark.parametrize(
    ("matches", "error"),
    [({}, "no_location"), ({f"Ort{i}": "055580000000" for i in range(51)}, "refine_search")],
)
async def test_missing_and_ambiguous_searches_are_actionable(hass, matches, error):
    with patch(
        "custom_components.dlrg_duelmen.config_flow.async_search_regions",
        new=AsyncMock(return_value=matches),
    ):
        form = await start(hass)
        result = await hass.config_entries.flow.async_configure(form["flow_id"], {"search": "Ort"})
        assert result["errors"] == {"search": error}


async def test_directory_failure_has_a_translated_error(hass):
    with patch(
        "custom_components.dlrg_duelmen.config_flow.async_search_regions",
        new=AsyncMock(side_effect=TimeoutError),
    ):
        form = await start(hass)
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"search": "Dülmen"}
        )
        assert result["errors"] == {"base": "region_lookup_failed"}


async def test_warning_api_failure_prevents_false_success(hass):
    with (
        patch(
            "custom_components.dlrg_duelmen.config_flow.async_search_regions",
            new=AsyncMock(return_value=MATCHES),
        ),
        patch(
            "custom_components.dlrg_duelmen.warnings.BBKClient.async_fetch",
            new=AsyncMock(side_effect=ClientConnectionError),
        ),
    ):
        form = await start(hass)
        await hass.config_entries.flow.async_configure(form["flow_id"], {"search": "Dülmen"})
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"location_name": "Dülmen (Coesfeld)", "settings": SETTINGS}
        )
        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "warning_fetch_failed"}


async def test_same_county_is_not_configured_twice(hass):
    MockConfigEntry(
        domain=DOMAIN, data={"module": "nina"}, unique_id="nina_055580000000"
    ).add_to_hass(hass)
    with patch(
        "custom_components.dlrg_duelmen.config_flow.async_search_regions",
        new=AsyncMock(return_value=MATCHES),
    ):
        form = await start(hass)
        await hass.config_entries.flow.async_configure(form["flow_id"], {"search": "Dülmen"})
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"location_name": "Dülmen (Coesfeld)", "settings": SETTINGS}
        )
        assert result["reason"] == "already_configured"


async def test_options_change_filters_without_an_api_call(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "module": "nina",
            "region_code": "055580000000",
            "location_name": "Dülmen",
            **SETTINGS,
        },
    )
    entry.add_to_hass(hass)
    form = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        form["flow_id"], {**SETTINGS, "minimum_severity": "severe", "categories": ["fire"]}
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert entry.options["minimum_severity"] == "severe"
    assert entry.options["categories"] == ["fire"]


async def test_reconfigure_changes_location_and_unique_id(hass):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "module": "nina",
            "region_code": "055150000000",
            "location_name": "Münster",
            **SETTINGS,
        },
        unique_id="nina_055150000000",
    )
    entry.add_to_hass(hass)
    with (
        patch(
            "custom_components.dlrg_duelmen.config_flow.async_search_regions",
            new=AsyncMock(return_value=MATCHES),
        ),
        patch(
            "custom_components.dlrg_duelmen.warnings.BBKClient.async_fetch",
            new=AsyncMock(return_value=[]),
        ),
        patch("homeassistant.config_entries.ConfigEntries.async_reload", return_value=True),
    ):
        form = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
        )
        await hass.config_entries.flow.async_configure(form["flow_id"], {"search": "Dülmen"})
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"location_name": "Dülmen (Coesfeld)", "settings": SETTINGS}
        )
        assert result["reason"] == "reconfigure_successful"
        assert entry.unique_id == "nina_055580000000"


@pytest.mark.parametrize("language", ["de", "en"])
async def test_native_translations_cover_every_visible_warning_step(hass, language):
    texts = await async_get_translations(hass, language, "config", {DOMAIN})
    prefix = f"component.{DOMAIN}.config.step."
    for key in [
        "module.title",
        "module.menu_options.nina",
        "module.menu_options.display",
        "nina.title",
        "nina.description",
        "nina.data.search",
        "nina_settings.title",
        "nina_settings.data.location_name",
        "nina_settings.sections.settings.data.minimum_severity",
        "nina_settings.sections.settings.data.categories",
    ]:
        assert texts[prefix + key]
