"""Diagnostics support for the Hopeway integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_PASSWORD
from .coordinator import HopewayCoordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return diagnostics with the local password redacted."""

    coordinator: HopewayCoordinator = entry.runtime_data
    data = coordinator.data
    return {
        "entry": {
            "title": entry.title,
            "data": {
                **{k: v for k, v in entry.data.items() if k != CONF_PASSWORD},
                CONF_PASSWORD: "**REDACTED**",
            },
            "options": dict(entry.options),
        },
        "last_update_success": coordinator.last_update_success,
        "snapshot": {
            "info": data.info if data else {},
            "motion": data.motion if data else {},
            "led": data.led if data else {},
            "storage": data.storage if data else {},
            "intelligent": data.intelligent if data else {},
            "ini": data.ini if data else {},
        },
    }
