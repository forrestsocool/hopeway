"""Tiny Home Assistant stubs used only by the offline unit tests.

The repository's CI installs pytest but not Home Assistant, so the tests must
not depend on the real package.  Only the handful of names imported by the
integration modules are provided.  The stubs intentionally keep the same
attribute/property contract that the real classes expose to our code.
"""

from __future__ import annotations

import sys
import types


class Entity:
    _attr_has_entity_name = False
    _attr_unique_id = None
    _attr_translation_key = None
    _attr_device_class = None
    _attr_entity_category = None
    _attr_icon = None

    def __init__(self, *args, **kwargs) -> None:
        pass

    @property
    def unique_id(self):
        return self._attr_unique_id

    @property
    def translation_key(self):
        return self._attr_translation_key

    @property
    def device_class(self):
        return self._attr_device_class

    @property
    def entity_category(self):
        return self._attr_entity_category

    @property
    def icon(self):
        return self._attr_icon

    @property
    def has_entity_name(self):
        return self._attr_has_entity_name

    def async_write_ha_state(self) -> None:
        pass


class CoordinatorEntity(Entity):
    def __init__(self, coordinator) -> None:
        self.coordinator = coordinator
        super().__init__()

    def __class_getitem__(cls, item):
        return cls

    def _handle_coordinator_update(self) -> None:
        pass


class DataUpdateCoordinator:
    last_update_success = True

    def __init__(self, *args, **kwargs) -> None:
        pass

    def __class_getitem__(cls, item):
        return cls

    def async_update_listeners(self) -> None:
        pass

    async def async_request_refresh(self) -> None:
        pass


class ButtonEntity(Entity):
    pass


class SwitchEntity(Entity):
    pass


class ButtonDeviceClass:
    RESTART = "restart"


class EntityCategory:
    CONFIG = "config"
    DIAGNOSTIC = "diagnostic"


class Platform:
    BINARY_SENSOR = "binary_sensor"
    BUTTON = "button"
    SENSOR = "sensor"
    SWITCH = "switch"


class HomeAssistant:
    pass


class ConfigEntry:
    def __class_getitem__(cls, item):
        return cls


class DeviceInfo(dict):
    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)


class HomeAssistantError(Exception):
    pass


class ConfigEntryAuthFailed(Exception):
    pass


class UpdateFailed(Exception):
    pass


def _module(name: str, **attrs) -> types.ModuleType:
    module = types.ModuleType(name)
    for key, value in attrs.items():
        setattr(module, key, value)
    sys.modules[name] = module
    return module


def install() -> None:
    """Install the stub package tree into :data:`sys.modules`."""

    package = _module("homeassistant")
    package.__path__ = []  # mark as a package
    _module("homeassistant.core", HomeAssistant=HomeAssistant)
    _module("homeassistant.config_entries", ConfigEntry=ConfigEntry)
    _module(
        "homeassistant.const",
        EntityCategory=EntityCategory,
        Platform=Platform,
    )
    _module(
        "homeassistant.exceptions",
        HomeAssistantError=HomeAssistantError,
        ConfigEntryAuthFailed=ConfigEntryAuthFailed,
    )

    helpers = _module("homeassistant.helpers")
    helpers.__path__ = []
    _module("homeassistant.helpers.entity", Entity=Entity)
    _module(
        "homeassistant.helpers.entity_platform",
        AddEntitiesCallback=object,
    )
    _module("homeassistant.helpers.device_registry", DeviceInfo=DeviceInfo)
    _module(
        "homeassistant.helpers.update_coordinator",
        CoordinatorEntity=CoordinatorEntity,
        DataUpdateCoordinator=DataUpdateCoordinator,
        UpdateFailed=UpdateFailed,
    )

    components = _module("homeassistant.components")
    components.__path__ = []
    _module(
        "homeassistant.components.button",
        ButtonEntity=ButtonEntity,
        ButtonDeviceClass=ButtonDeviceClass,
    )
    _module("homeassistant.components.switch", SwitchEntity=SwitchEntity)
