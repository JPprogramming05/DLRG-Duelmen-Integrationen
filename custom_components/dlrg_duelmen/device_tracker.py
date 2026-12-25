"""Shared device_tracker platform for bundled alarm providers."""

from .providers import async_setup_provider_platform


async def async_setup_entry(hass, entry, async_add_entities):
    await async_setup_provider_platform(hass, entry, async_add_entities, "device_tracker")
