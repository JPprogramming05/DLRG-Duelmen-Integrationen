"""Verify native resource registration and delivery, not only JavaScript in isolation."""

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceYAMLCollection
from homeassistant.setup import async_setup_component

from custom_components.samsungtv_mdc.const import DOMAIN
from custom_components.samsungtv_mdc.frontend import CARD_PATH, async_register_card


async def test_native_dashboard_resource_is_created_once_and_updated_in_place(hass):
    assert await async_setup_component(hass, "frontend", {})
    resources = hass.data[LOVELACE_DATA].resources
    assert not resources.loaded
    await async_register_card(hass, "0.2.0")
    assert resources.loaded
    original = resources.async_items()[0].copy()
    await async_register_card(hass, "0.2.1")
    await async_register_card(hass, "0.2.1")
    assert resources.async_items() == [
        {"id": original["id"], "url": f"{CARD_PATH}?v=0.2.1", "type": "module"}
    ]
    assert f"{CARD_PATH}?v=0.2.1" in hass.data[DATA_EXTRA_MODULE_URL].urls


async def test_only_own_local_resources_are_updated_and_deduplicated(hass):
    assert await async_setup_component(hass, "frontend", {})
    resources = hass.data[LOVELACE_DATA].resources
    await resources.async_get_info()
    original = await resources.async_create_item({"url": CARD_PATH, "res_type": "js"})
    await resources.async_create_item({"url": f"{CARD_PATH}?v=old", "res_type": "module"})
    unrelated = await resources.async_create_item(
        {"url": "/local/my-card.js", "res_type": "module"}
    )
    remote = await resources.async_create_item(
        {"url": f"https://example.test{CARD_PATH}", "res_type": "module"}
    )
    await async_register_card(hass, "0.2.1")
    items = resources.async_items()
    assert len(items) == 3
    assert unrelated in items
    assert remote in items
    assert {"id": original["id"], "url": f"{CARD_PATH}?v=0.2.1", "type": "module"} in items


async def test_yaml_resources_are_unchanged_and_global_module_is_available(hass):
    assert await async_setup_component(hass, "frontend", {})
    original = [{"url": "/local/user-card.js", "type": "module"}]
    resources = ResourceYAMLCollection(original.copy())
    hass.data[LOVELACE_DATA].resources = resources
    await async_register_card(hass, "0.2.1")
    assert resources.async_items() == original
    assert f"{CARD_PATH}?v=0.2.1" in hass.data[DATA_EXTRA_MODULE_URL].urls


async def test_registered_module_is_available_over_native_http_and_resource_api(
    hass, hass_client_no_auth, hass_ws_client
):
    assert await async_setup_component(hass, DOMAIN, {})
    client = await hass_client_no_auth()
    response = await client.get(f"{CARD_PATH}?v=0.2.1")
    assert response.status == 200
    assert response.content_type in {"text/javascript", "application/javascript"}
    assert 'customElements.define("dlrg-announcement-card"' in await response.text()
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "lovelace/resources/list"})
    result = await ws.receive_json()
    assert result["success"]
    assert any(
        item["url"] == f"{CARD_PATH}?v=0.2.1" and item["type"] == "module"
        for item in result["result"]
    )
    await ws.close()
