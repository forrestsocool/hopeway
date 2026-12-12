"""Shared entity helpers for the Hopeway integration."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import HopewayCoordinator


class HopewayEntity(CoordinatorEntity[HopewayCoordinator]):
    """Base class for all Hopeway entities."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: HopewayCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"

    @property
    def device_info(self) -> DeviceInfo:
        data = self.coordinator.data
        connections: set[tuple[str, str]] = set()
        if data and data.mac_address:
            connections.add(("mac", data.mac_address))
        return DeviceInfo(
            identifiers={(DOMAIN, self.coordinator.entry.entry_id)},
            manufacturer=MANUFACTURER,
            model=data.model if data else "HW-263",
            name=self.coordinator.entry.title,
            sw_version=data.firmware_version if data else None,
            connections=connections,
            configuration_url=f"http://{self.coordinator.client.host}",
        )
