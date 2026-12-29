"""Shared select platform for bundled alarm providers and Samsung MDC."""

from .mdc_entities import MDCSelect, async_add_discovered, confirmed
from .providers import async_setup_provider_platform


async def async_setup_entry(hass, entry, async_add_entities):
    if await async_setup_provider_platform(hass, entry, async_add_entities, "select"):
        return
    runtime = entry.runtime_data
    async_add_discovered(
        entry,
        async_add_entities,
        {
            command: (
                lambda command=command: confirmed(runtime, command),
                lambda command=command: MDCSelect(runtime, command),
            )
            for command in ("input_source", "energy_saving", "picture_mode", "sound_mode")
        },
    )
