"""Binary sensors for the Hopeway camera."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import HopewayCoordinator
from .entity import HopewayEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hopeway binary sensors from a config entry."""

    coordinator: HopewayCoordinator = entry.runtime_data
    async_add_entities([HopewayConnectivityBinarySensor(coordinator)])


class HopewayConnectivityBinarySensor(HopewayEntity, BinarySensorEntity):
    """Whether the camera answered the latest local poll."""

    _attr_translation_key = "connectivity"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "connectivity")

    @property
    def available(self) -> bool:
        # The entity itself must stay available so a disconnected camera shows
        # as "off" instead of disappearing from the dashboard.
        return True

    @property
    def is_on(self) -> bool:
        return self.coordinator.last_update_success
