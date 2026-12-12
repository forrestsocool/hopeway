"""Sensor entities for the Hopeway camera."""

from __future__ import annotations

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import HopewayCoordinator
from .entity import HopewayEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hopeway sensors from a config entry."""

    coordinator: HopewayCoordinator = entry.runtime_data
    async_add_entities(
        [
            HopewayBatterySensor(coordinator),
            HopewayWifiSsidSensor(coordinator),
            HopewayIpAddressSensor(coordinator),
            HopewayMacAddressSensor(coordinator),
            HopewayFirmwareSensor(coordinator),
            HopewayModelSensor(coordinator),
            HopewaySdCardStatusSensor(coordinator),
            HopewayMotionSensitivitySensor(coordinator),
        ]
    )


class HopewayBatterySensor(HopewayEntity, SensorEntity):
    """Camera battery level."""

    _attr_translation_key = "battery"
    _attr_device_class = SensorDeviceClass.BATTERY
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = PERCENTAGE

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "battery")

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.battery_level if self.coordinator.data else None


class HopewayWifiSsidSensor(HopewayEntity, SensorEntity):
    """Connected Wi-Fi SSID."""

    _attr_translation_key = "wifi_ssid"
    _attr_icon = "mdi:wifi"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "wifi_ssid")

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.wifi_ssid if self.coordinator.data else None


class HopewayIpAddressSensor(HopewayEntity, SensorEntity):
    """Camera LAN IP address."""

    _attr_translation_key = "ip_address"
    _attr_icon = "mdi:ip-network"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "ip_address")

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.ip_address if self.coordinator.data else None


class HopewayMacAddressSensor(HopewayEntity, SensorEntity):
    """Camera MAC address."""

    _attr_translation_key = "mac_address"
    _attr_icon = "mdi:network"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "mac_address")

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.mac_address if self.coordinator.data else None


class HopewayFirmwareSensor(HopewayEntity, SensorEntity):
    """Camera firmware version."""

    _attr_translation_key = "firmware"
    _attr_icon = "mdi:chip"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "firmware")

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.firmware_version if self.coordinator.data else None


class HopewayModelSensor(HopewayEntity, SensorEntity):
    """Camera hardware model."""

    _attr_translation_key = "model"
    _attr_icon = "mdi:cctv"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "model")

    @property
    def native_value(self) -> str | None:
        return self.coordinator.data.model if self.coordinator.data else None


class HopewaySdCardStatusSensor(HopewayEntity, SensorEntity):
    """SD-card status reported by the camera."""

    _attr_translation_key = "sd_card_status"
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["no_card", "normal", "formatting", "error", "unknown"]
    _attr_icon = "mdi:sd"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "sd_card_status")

    @property
    def native_value(self) -> str | None:
        if not self.coordinator.data:
            return None
        status = self.coordinator.data.sd_card_status_name
        return status if status in self._attr_options else "unknown"


class HopewayMotionSensitivitySensor(HopewayEntity, SensorEntity):
    """Configured motion-detection sensitivity."""

    _attr_translation_key = "motion_sensitivity"
    _attr_icon = "mdi:tune"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "motion_sensitivity")

    @property
    def native_value(self) -> int | None:
        return self.coordinator.data.motion_sensitivity if self.coordinator.data else None
