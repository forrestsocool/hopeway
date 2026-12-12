"""Hopeway local camera integration."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .const import CONF_HOST, CONF_PASSWORD, CONF_PORT, DEFAULT_PASSWORD, DEFAULT_PORT
from .coordinator import HopewayCoordinator
from .protocol import HopewayClient

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.SENSOR,
    Platform.SWITCH,
]

HopewayConfigEntry = ConfigEntry[HopewayCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: HopewayConfigEntry) -> bool:
    """Set up one Hopeway camera from a config entry."""

    client = HopewayClient(
        host=entry.data[CONF_HOST],
        port=entry.data.get(CONF_PORT, DEFAULT_PORT),
        password=entry.data.get(CONF_PASSWORD, DEFAULT_PASSWORD),
    )
    coordinator = HopewayCoordinator(hass, entry, client)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HopewayConfigEntry) -> bool:
    """Unload a Hopeway camera."""

    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.client.async_close()
    return unloaded
