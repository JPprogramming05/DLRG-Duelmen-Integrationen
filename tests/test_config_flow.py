"""Exercise the actual HA configuration flow, including reconfiguration."""

from datetime import timedelta
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry
from samsung_mdc.exceptions import MDCResponseError, MDCTLSAuthFailed, MDCTLSRequired, NAKError

from custom_components.samsungtv_mdc.config_flow import (
    InvalidPin,
    _current_entry_values,
    _normalized_pin,
)
from custom_components.samsungtv_mdc.const import DOMAIN

BASE = {"host": "192.168.1.50", "display_id": 1, "port": 1515, "scan_interval": 30}


@pytest.mark.parametrize("pin", ["abc", "123", "１２３４", "12 34", "1234567890123"])
def test_invalid_pin(pin):
    with pytest.raises(InvalidPin):
        _normalized_pin(pin)


def test_interval_in_seconds():
    entry = MockConfigEntry(domain=DOMAIN, data={**BASE, "scan_interval": timedelta(seconds=30)})
    assert _current_entry_values(entry)["scan_interval"] == 30


async def test_user_flow(hass):
    with (
        patch("custom_components.samsungtv_mdc.config_flow.SamsungMDCDevice") as cls,
        patch("custom_components.samsungtv_mdc.async_setup_entry", return_value=True),
    ):
        cls.return_value.async_status = AsyncMock(return_value=(1, 20, 0, 33))
        cls.return_value.async_close = AsyncMock()
        menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        form = await hass.config_entries.flow.async_configure(
            menu["flow_id"], {"next_step_id": "display"}
        )
        assert "pin" in [key.schema for key in form["data_schema"].schema]
        result = await hass.config_entries.flow.async_configure(
            form["flow_id"], {**BASE, "host": "  FLIP.LOCAL.  ", "pin": "0123"}
        )
        await hass.async_block_till_done()
        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"]["host"] == "flip.local"
        assert result["data"]["pin"] == "0123"
        cls.return_value.async_close.assert_awaited_once()


@pytest.mark.parametrize(("language", "label"), [("de", "Durchsagen"), ("en", "Announcements")])
async def test_module_menu_has_explicit_labels_and_real_loaded_translations(hass, language, label):
    from homeassistant.helpers.translation import async_get_translations

    hass.config.language = language
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] == FlowResultType.MENU
    assert result["step_id"] == "module"
    assert result["menu_options"] == {"display": "Samsung Flip", "announcements": label}
    translations = await async_get_translations(hass, language, "config", {DOMAIN})
    prefix = f"component.{DOMAIN}.config.step."
    assert translations[prefix + "module.title"] == "DLRG Dülmen Integration"
    assert translations[prefix + "module.description"]
    for step in result["menu_options"]:
        assert translations[prefix + "module.menu_options." + step]
        assert translations[prefix + step + ".title"]


async def test_announcements_module_cannot_be_added_twice(hass):
    entry = MockConfigEntry(
        domain=DOMAIN, data={"module": "announcements"}, unique_id="dlrg-announcements"
    )
    entry.add_to_hass(hass)
    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        menu["flow_id"], {"next_step_id": "announcements"}
    )
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (ConnectionRefusedError(), "cannot_connect"),
        (MDCResponseError("invalid"), "cannot_connect"),
        (MDCTLSAuthFailed(1), "invalid_auth"),
        (MDCTLSRequired(), "invalid_auth"),
        (NAKError(1), "unsupported_device"),
    ],
)
async def test_connection_errors(hass, error, message):
    with patch("custom_components.samsungtv_mdc.config_flow.SamsungMDCDevice") as cls:
        cls.return_value.async_status = AsyncMock(side_effect=error)
        cls.return_value.async_close = AsyncMock()
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}, data=BASE
        )
        assert result["errors"] == {"base": message}
        cls.return_value.async_close.assert_awaited_once()


async def test_duplicate_without_network(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=BASE, unique_id="192.168.1.50-1")
    entry.add_to_hass(hass)
    with patch("custom_components.samsungtv_mdc.config_flow._try_connect") as connect:
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}, data=BASE
        )
        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "already_configured"
        connect.assert_not_called()


async def test_reconfigure_same_display_preserves_pin(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={**BASE, "pin": "0123"}, unique_id="192.168.1.50-1")
    entry.add_to_hass(hass)
    with (
        patch(
            "custom_components.samsungtv_mdc.config_flow._try_connect",
            new=AsyncMock(return_value="Flip"),
        ),
        patch(
            "homeassistant.config_entries.ConfigEntries.async_reload", return_value=True
        ) as reload,
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": "reconfigure", "entry_id": entry.entry_id},
            data={**BASE, "scan_interval": 45},
        )
        await hass.async_block_till_done()
        assert result["reason"] == "reconfigure_successful"
        assert entry.data["pin"] == "0123"
        assert entry.data["scan_interval"] == 45
        assert reload.call_count == 1


async def test_options_offline(hass):
    entry = MockConfigEntry(domain=DOMAIN, data=BASE)
    entry.add_to_hass(hass)
    with patch("custom_components.samsungtv_mdc.config_flow._try_connect") as connect:
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"scan_interval": 60}
        )
        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert entry.options["scan_interval"] == 60
        connect.assert_not_called()


async def test_reconfigure_duplicate_is_rejected(hass):
    first = MockConfigEntry(domain=DOMAIN, data=BASE, unique_id="192.168.1.50-1")
    second = MockConfigEntry(
        domain=DOMAIN, data={**BASE, "host": "192.168.1.51"}, unique_id="192.168.1.51-1"
    )
    first.add_to_hass(hass)
    second.add_to_hass(hass)
    with patch(
        "custom_components.samsungtv_mdc.config_flow._try_connect",
        new=AsyncMock(return_value="Flip"),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "reconfigure", "entry_id": second.entry_id}, data=BASE
        )
        assert result["type"] == FlowResultType.ABORT
        assert result["reason"] == "already_configured"
        assert second.data["host"] == "192.168.1.51"


async def test_reauth_pin_can_be_replaced(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={**BASE, "pin": "0123"}, unique_id="192.168.1.50-1")
    entry.add_to_hass(hass)
    with (
        patch(
            "custom_components.samsungtv_mdc.config_flow._try_connect",
            new=AsyncMock(return_value="Flip"),
        ),
        patch("homeassistant.config_entries.ConfigEntries.async_reload", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "reauth", "entry_id": entry.entry_id}, data=entry.data
        )
        assert result["step_id"] == "reauth_confirm"
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**BASE, "pin": "5678"}
        )
        await hass.async_block_till_done()
        assert result["reason"] == "reauth_successful"
        assert entry.data["pin"] == "5678"


async def test_reconfigure_can_disable_tls(hass):
    entry = MockConfigEntry(domain=DOMAIN, data={**BASE, "pin": "0123"}, unique_id="192.168.1.50-1")
    entry.add_to_hass(hass)
    with (
        patch(
            "custom_components.samsungtv_mdc.config_flow._try_connect",
            new=AsyncMock(return_value="Flip"),
        ),
        patch("homeassistant.config_entries.ConfigEntries.async_reload", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN,
            context={"source": "reconfigure", "entry_id": entry.entry_id},
            data={**BASE, "pin": ""},
        )
        await hass.async_block_till_done()
        assert result["reason"] == "reconfigure_successful"
        assert entry.data["pin"] is None


async def test_display_id_is_a_required_number_box(hass):
    import voluptuous as vol
    from homeassistant.helpers.selector import NumberSelector

    menu = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    form = await hass.config_entries.flow.async_configure(
        menu["flow_id"], {"next_step_id": "display"}
    )
    schema = form["data_schema"]
    field = next(key for key in schema.schema if key.schema == "display_id")
    number = schema.schema[field]
    assert isinstance(field, vol.Required)
    assert field.default is vol.UNDEFINED
    assert isinstance(number, NumberSelector)
    assert number.config["mode"] == "box"
    assert number.config["step"] == 1
    assert number.config["min"] == 0
    assert number.config["max"] == 254
    with pytest.raises(vol.Invalid):
        schema({key: value for key, value in BASE.items() if key != "display_id"})


@pytest.mark.parametrize("display_id", [0, 254])
async def test_display_id_limits_are_accepted_and_stored_as_integers(hass, display_id):
    with (
        patch(
            "custom_components.samsungtv_mdc.config_flow._try_connect",
            new=AsyncMock(return_value="Flip"),
        ),
        patch("custom_components.samsungtv_mdc.async_setup_entry", return_value=True),
    ):
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}, data={**BASE, "display_id": float(display_id)}
        )
        await hass.async_block_till_done()
        assert result["type"] == FlowResultType.CREATE_ENTRY
        assert result["data"]["display_id"] == display_id
        assert isinstance(result["data"]["display_id"], int)


async def test_fractional_display_id_is_rejected_without_connecting(hass):
    with patch("custom_components.samsungtv_mdc.config_flow._try_connect") as connect:
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}, data={**BASE, "display_id": 1.5}
        )
        assert result["errors"] == {"display_id": "invalid_display_id"}
        connect.assert_not_called()


def test_reconfigure_keeps_zero_display_id_in_number_box():
    from custom_components.samsungtv_mdc.config_flow import _options_schema

    schema = _options_schema({**BASE, "display_id": 0})
    field = next(key for key in schema.schema if key.schema == "display_id")
    assert field.default() == 0
    assert schema.schema[field].config["mode"] == "box"


@pytest.mark.parametrize(
    "error",
    [
        TimeoutError("connect timeout"),
        ConnectionRefusedError(111, "refused"),
        OSError(113, "no route to host"),
    ],
)
async def test_real_mdc_connect_failure_returns_cannot_connect(hass, caplog, error):
    """Use the real MDC client, retry logic and finally-block cleanup."""
    with patch(
        "samsung_mdc.connection.asyncio.open_connection", new=AsyncMock(side_effect=error)
    ) as connect:
        result = await hass.config_entries.flow.async_init(
            DOMAIN, context={"source": "user"}, data=BASE
        )
        assert result["type"] == FlowResultType.FORM
        assert result["errors"] == {"base": "cannot_connect"}
        assert connect.await_count == 2
        assert not any(
            "Unexpected Samsung Flip setup error" in record.message for record in caplog.records
        )
