"""Samsung MDC controls discovered using GET requests only."""

from .mdc_entities import MDCSwitch, async_add_discovered, confirmed


async def async_setup_entry(hass, entry, async_add_entities):
    runtime = entry.runtime_data
    async_add_discovered(
        entry,
        async_add_entities,
        {
            command: (
                lambda command=command: confirmed(runtime, command),
                lambda command=command: MDCSwitch(runtime, command),
            )
            for command in ("auto_source_switch", "panel_lock")
        },
    )
