"""Home Assistant test setup."""

import pytest

pytest_plugins = "pytest_homeassistant_custom_component"


@pytest.fixture(autouse=True)
def custom_integrations(enable_custom_integrations):
    """Load the repository's custom integration."""


@pytest.fixture
def hass_asyncio(hass):
    return hass
