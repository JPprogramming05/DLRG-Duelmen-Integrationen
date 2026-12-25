"""Verify native entity/device identity migration and discontinued-card cleanup."""

from unittest.mock import AsyncMock, patch

from homeassistant.components import frontend
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.dlrg_duelmen.const import DOMAIN
from custom_components.dlrg_duelmen.migration import OLD_CARD_PATH, async_cleanup_announcements


async def test_old_display_import_preserves_entity_id_device_and_user_settings(hass):
    old = MockConfigEntry(
        domain="samsungtv_mdc",
        title="Schulungsraum",
        data={"host": "192.168.1.50", "display_id": 1, "port": 1515},
        options={"scan_interval": 60},
        unique_id="legacy-display",
    )
    old.add_to_hass(hass)
    devices = dr.async_get(hass)
    device = devices.async_get_or_create(
        config_entry_id=old.entry_id,
        identifiers={("samsungtv_mdc", "legacy-display")},
        name="Mein Display",
    )
    registry = er.async_get(hass)
    entity = registry.async_get_or_create(
        "media_player",
        "samsungtv_mdc",
        "legacy-display-player",
        config_entry=old,
        device_id=device.id,
    )
    registry.async_update_entity(
        entity.entity_id, name="Mein benannter Bildschirm", icon="mdi:television"
    )
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert "legacy_display" in menu["menu_options"]
    form = await hass.config_entries.flow.async_configure(
        menu["flow_id"], {"next_step_id": "legacy_display"}
    )
    with (
        patch(
            "custom_components.dlrg_duelmen.SamsungMDCDataUpdateCoordinator.async_config_entry_first_refresh",
            new=AsyncMock(),
        ),
        patch(
            "homeassistant.config_entries.ConfigEntries.async_forward_entry_setups", new=AsyncMock()
        ),
    ):
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {"legacy_entry_id": old.entry_id}
        )
        await hass.async_block_till_done()
    entry = result["result"]
    migrated = registry.async_get(entity.entity_id)
    assert migrated.platform == DOMAIN
    assert migrated.config_entry_id == entry.entry_id
    assert migrated.device_id == device.id
    assert migrated.name == "Mein benannter Bildschirm"
    assert migrated.icon == "mdi:television"
    assert devices.async_get_device(identifiers={(DOMAIN, "legacy-display")}).id == device.id
    assert hass.config_entries.async_get_entry(old.entry_id) is None
    assert entry.options["scan_interval"] == 60
    assert "legacy_entry_id" not in entry.data
    await hass.config_entries.async_unload(entry.entry_id)


async def test_removed_announcements_are_stopped_without_touching_unrelated_resources(hass):
    assert await async_setup_component(hass, "frontend", {})
    old = MockConfigEntry(domain="samsungtv_mdc", data={"module": "announcements"})
    old.add_to_hass(hass)
    resources = hass.data[LOVELACE_DATA].resources
    await resources.async_get_info()
    await resources.async_create_item({"url": f"{OLD_CARD_PATH}?v=0.2.1", "res_type": "module"})
    keep = await resources.async_create_item({"url": "/local/my-card.js", "res_type": "module"})
    frontend.add_extra_js_url(hass, f"{OLD_CARD_PATH}?v=0.2.1")
    await async_cleanup_announcements(hass)
    assert hass.config_entries.async_get_entry(old.entry_id) is None
    assert resources.async_items() == [keep]
    assert not hass.data[frontend.DATA_EXTRA_MODULE_URL].urls


async def test_registry_collision_aborts_before_modifying_old_entities(hass):
    import pytest
    from homeassistant.exceptions import ConfigEntryNotReady

    from custom_components.dlrg_duelmen.migration import async_migrate_display

    old = MockConfigEntry(domain="samsungtv_mdc", data={"host": "192.168.1.50", "display_id": 1})
    old.add_to_hass(hass)
    new = MockConfigEntry(domain=DOMAIN, data={**old.data, "legacy_entry_id": old.entry_id})
    new.add_to_hass(hass)
    registry = er.async_get(hass)
    old_entity = registry.async_get_or_create("sensor", "samsungtv_mdc", "shared", config_entry=old)
    existing = registry.async_get_or_create("sensor", DOMAIN, "shared", config_entry=new)
    with pytest.raises(ConfigEntryNotReady):
        await async_migrate_display(hass, new)
    assert registry.async_get(old_entity.entity_id).platform == "samsungtv_mdc"
    assert registry.async_get(existing.entity_id).platform == DOMAIN
    assert hass.config_entries.async_get_entry(old.entry_id) is old


async def test_late_legacy_component_loading_cannot_leave_its_card_registered(hass):
    from homeassistant.const import EVENT_COMPONENT_LOADED

    from custom_components.dlrg_duelmen.frontend import CARD_PATH

    assert await async_setup_component(hass, DOMAIN, {})
    resources = hass.data[LOVELACE_DATA].resources
    old_url = "https://ha.example.test/local/dlrg-announcement-card.js?v=0.2.1"
    await resources.async_create_item({"url": old_url, "res_type": "module"})
    frontend.add_extra_js_url(hass, old_url)
    keep = await resources.async_create_item({"url": "/local/my-card.js", "res_type": "module"})
    hass.bus.async_fire(EVENT_COMPONENT_LOADED, {"component": "samsungtv_mdc"})
    await hass.async_block_till_done()
    items = resources.async_items()
    assert all(item["url"] != old_url for item in items)
    assert keep in items
    assert any(item["url"].startswith(CARD_PATH) for item in items)
    assert old_url not in hass.data[frontend.DATA_EXTRA_MODULE_URL].urls
