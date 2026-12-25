"""DIVERA device actions exposed through the shared integration."""

from .modules.divera.device_action import (
    ACTION_SCHEMA,
    async_call_action_from_config,
    async_get_action_capabilities,
    async_get_actions,
    async_validate_action_config,
)

__all__ = [
    "ACTION_SCHEMA",
    "async_call_action_from_config",
    "async_get_action_capabilities",
    "async_get_actions",
    "async_validate_action_config",
]
