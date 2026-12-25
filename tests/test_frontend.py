"""Native module delivery and resource registration for all NINA card variants."""

from homeassistant.components import frontend
from homeassistant.components.lovelace import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceYAMLCollection
from homeassistant.setup import async_setup_component

from custom_components.dlrg_duelmen.const import DOMAIN
from custom_components.dlrg_duelmen.frontend import (
    ALARM_CARD_PATH,
    CARD_PATH,
    DATA_KEY,
    async_setup_frontend,
)


async def test_setup_publishes_javascript_and_one_dashboard_resource(
    hass, hass_client_no_auth, hass_ws_client
):
    assert await async_setup_component(hass, DOMAIN, {})
    await async_setup_frontend(hass)
    resources = hass.data[LOVELACE_DATA].resources.async_items()
    own = [item for item in resources if item["url"].startswith(CARD_PATH)]
    assert len(own) == 1
    assert own[0]["type"] == "module"
    assert own[0]["url"] in hass.data[frontend.DATA_EXTRA_MODULE_URL].urls
    client = await hass_client_no_auth()
    response = await client.get(own[0]["url"])
    assert response.status == 200
    assert response.content_type in {"text/javascript", "application/javascript"}
    body = await response.text()
    for variant in ("horizontal", "vertical", "details"):
        assert f"dlrg-nina-ampel-{variant}" in body
    ws = await hass_ws_client(hass)
    await ws.send_json({"id": 1, "type": "lovelace/resources/list"})
    result = await ws.receive_json()
    assert result["success"]
    assert own[0] in result["result"]
    await ws.close()


async def test_old_local_resource_is_updated_and_duplicates_removed(hass):
    assert await async_setup_component(hass, "frontend", {})
    resources = hass.data[LOVELACE_DATA].resources
    await resources.async_get_info()
    first = await resources.async_create_item({"url": CARD_PATH + "?v=old", "res_type": "js"})
    await resources.async_create_item({"url": CARD_PATH, "res_type": "module"})
    other = await resources.async_create_item({"url": "/local/user.js", "res_type": "module"})
    remote = await resources.async_create_item(
        {"url": "https://example.test" + CARD_PATH, "res_type": "module"}
    )
    await async_setup_frontend(hass)
    items = resources.async_items()
    assert len(items) == 5
    assert other in items and remote in items
    updated = next(item for item in items if item["id"] == first["id"])
    assert updated["url"] == hass.data[DATA_KEY]
    assert updated["type"] == "module"


async def test_yaml_is_not_modified_and_module_still_registered(hass):
    assert await async_setup_component(hass, "frontend", {})
    original = [{"url": "/local/user.js", "type": "module"}]
    resources = ResourceYAMLCollection(original.copy())
    hass.data[LOVELACE_DATA].resources = resources
    await async_setup_frontend(hass)
    assert resources.async_items() == original
    assert hass.data[DATA_KEY] in hass.data[frontend.DATA_EXTRA_MODULE_URL].urls


async def test_alarm_module_is_public_code_and_registered_once(hass, hass_client_no_auth):
    assert await async_setup_component(hass, DOMAIN, {})
    await async_setup_frontend(hass)
    own = [
        item
        for item in hass.data[LOVELACE_DATA].resources.async_items()
        if item["url"].startswith(ALARM_CARD_PATH)
    ]
    assert len(own) == 1 and own[0]["type"] == "module"
    assert own[0]["url"] in hass.data[frontend.DATA_EXTRA_MODULE_URL].urls
    client = await hass_client_no_auth()
    response = await client.get(own[0]["url"])
    assert response.status == 200
    assert "dlrg-alarmdisplay-card" in await response.text()
