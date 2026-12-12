"""Offline tests for the reboot button and the renamed IR-Cut switch."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "custom_components"))

import ha_stub  # noqa: E402

ha_stub.install()

from homeassistant.exceptions import HomeAssistantError  # noqa: E402
from hopeway.button import HopewayRebootButton, async_setup_entry  # noqa: E402
from hopeway.protocol import HopewayProtocolError  # noqa: E402
from hopeway.switch import HopewayIrCutSwitch  # noqa: E402

ENTRY_ID = "0123456789abcdef"


class FakeCoordinator:
    """Minimal stand-in for HopewayCoordinator."""

    def __init__(self) -> None:
        self.entry = SimpleNamespace(entry_id=ENTRY_ID)
        self.client = SimpleNamespace(host="192.0.2.10")
        self.data = None
        self.reboot_calls = 0
        self.error: Exception | None = None

    async def async_reboot(self) -> str:
        self.reboot_calls += 1
        if self.error is not None:
            raise self.error
        return "Rebooting in 60 seconds."


def test_reboot_button_metadata() -> None:
    button = HopewayRebootButton(FakeCoordinator())
    assert button.unique_id == f"{ENTRY_ID}_reboot"
    assert button.translation_key == "reboot"
    assert button.device_class == "restart"
    assert button.entity_category == "config"
    assert button.icon == "mdi:restart"
    assert button.has_entity_name is True


def test_reboot_button_press_calls_coordinator() -> None:
    coordinator = FakeCoordinator()
    button = HopewayRebootButton(coordinator)
    asyncio.run(button.async_press())
    assert coordinator.reboot_calls == 1


def test_reboot_button_press_surfaces_errors() -> None:
    coordinator = FakeCoordinator()
    coordinator.error = HopewayProtocolError("ONVIF SystemReboot returned HTTP 500")
    button = HopewayRebootButton(coordinator)
    with pytest.raises(HomeAssistantError, match="Camera reboot failed"):
        asyncio.run(button.async_press())
    assert coordinator.reboot_calls == 1


def test_button_platform_adds_one_entity() -> None:
    coordinator = FakeCoordinator()
    entry = SimpleNamespace(runtime_data=coordinator)
    added: list = []
    asyncio.run(async_setup_entry(None, entry, added.extend))
    assert len(added) == 1
    assert isinstance(added[0], HopewayRebootButton)
    assert added[0].coordinator is coordinator


def test_ir_cut_switch_keeps_unique_id_after_rename() -> None:
    switch = HopewayIrCutSwitch(FakeCoordinator())
    assert switch.unique_id == f"{ENTRY_ID}_ir_cut"
    assert switch.translation_key == "ir_cut"
