"""Switch entities for the Hopeway camera."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import HopewayCoordinator
from .entity import HopewayEntity
from .protocol import HopewayError


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Hopeway switches from a config entry."""

    coordinator: HopewayCoordinator = entry.runtime_data
    async_add_entities(
        [
            HopewayMotionDetectionSwitch(coordinator),
            HopewayAlarmVoiceSwitch(coordinator),
            HopewayInfraredLedSwitch(coordinator),
            HopewayIndicatorLedSwitch(coordinator),
            HopewayIrCutSwitch(coordinator),
        ]
    )


class _HopewaySwitch(HopewayEntity, SwitchEntity):
    """Base switch with common command error handling."""

    def __init__(self, coordinator: HopewayCoordinator, key: str) -> None:
        super().__init__(coordinator, key)
        self._attr_entity_category = None

    async def _set(self, enabled: bool, method: str) -> None:
        try:
            await getattr(self.coordinator, method)(enabled)
        except HopewayError as err:
            raise HomeAssistantError(f"Camera command failed: {err}") from err


class HopewayMotionDetectionSwitch(_HopewaySwitch):
    """Enable/disable motion-triggered alarms."""

    _attr_translation_key = "motion_detection"
    _attr_icon = "mdi:motion-sensor"

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "motion_detection")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data and self.coordinator.data.motion_detection)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True, "async_set_motion_detection")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False, "async_set_motion_detection")


class HopewayAlarmVoiceSwitch(_HopewaySwitch):
    """Enable/disable the camera's local alarm voice."""

    _attr_translation_key = "alarm_voice"
    _attr_icon = "mdi:volume-high"

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "alarm_voice")

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data and self.coordinator.data.alarm_voice)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True, "async_set_alarm_voice")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False, "async_set_alarm_voice")


class HopewayInfraredLedSwitch(_HopewaySwitch):
    """Control the IR illuminator."""

    _attr_translation_key = "infrared_led"
    _attr_icon = "mdi:led-on"

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "infrared_led")
        self._attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data and self.coordinator.data.infrared_led)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True, "async_set_infrared_led")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False, "async_set_infrared_led")


class HopewayIrCutSwitch(_HopewaySwitch):
    """Control the camera's IR-Cut filter position."""

    _attr_translation_key = "ir_cut"
    _attr_icon = "mdi:camera-iris"

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "ir_cut")
        self._attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data and self.coordinator.data.ir_cut)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True, "async_set_ir_cut")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False, "async_set_ir_cut")


class HopewayIndicatorLedSwitch(_HopewaySwitch):
    """Control the camera status/indicator LED."""

    _attr_translation_key = "indicator_led"
    _attr_icon = "mdi:led-outline"

    def __init__(self, coordinator: HopewayCoordinator) -> None:
        super().__init__(coordinator, "indicator_led")
        self._attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool:
        return bool(self.coordinator.data and self.coordinator.data.indicator_led)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._set(True, "async_set_indicator_led")

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._set(False, "async_set_indicator_led")
