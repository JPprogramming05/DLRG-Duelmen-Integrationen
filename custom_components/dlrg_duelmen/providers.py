"""Dispatch shared platforms to their bundled providers."""

from importlib import import_module

PROVIDERS = {"groupalarm", "divera"}


def provider_module(name, platform=None):
    if name not in PROVIDERS:
        raise ValueError("Unknown provider")
    return import_module(f".modules.{name}" + (f".{platform}" if platform else ""), __package__)


async def async_setup_provider_platform(hass, entry, add_entities, platform):
    provider = entry.data.get("module")
    if provider not in PROVIDERS:
        return False
    await provider_module(provider, platform).async_setup_entry(hass, entry, add_entities)
    return True
