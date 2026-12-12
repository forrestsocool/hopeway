"""Button entities for the Hopeway camera."""

from __future__ import annotations

import logging

from homeassistant.components.button import ButtonDeviceClass, ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import HopewayCoordinator
from .entity import HopewayEntity
from .protocol import HopewayError

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hopeway buttons from a config entry."""

    coordinator: HopewayCoordinator = entry.runtime_data
    async_add_entities([HopewayRebootButton(coordinator)])


class HopewayRebootButton(HopewayEntity, ButtonEntity):
    """Reboot the camera through its ONVIF device service."""

    _attr_translation_key = "reboot"
    _attr_device_class = ButtonDeviceClass.RESTART
    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:restart"

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "reboot")

    async def async_press(self) -> None:
        try:
            message = await self.coordinator.async_reboot()
        except HopewayError as err:
            raise HomeAssistantError(f"Camera reboot failed: {err}") from err
        _LOGGER.info("Camera %s is rebooting: %s", self.coordinator.client.host, message)
