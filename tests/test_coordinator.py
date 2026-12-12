"""Offline tests for the coordinator reboot grace period."""

from __future__ import annotations

import asyncio
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "custom_components"))

import ha_stub  # noqa: E402

ha_stub.install()

from homeassistant.helpers.update_coordinator import UpdateFailed  # noqa: E402
from hopeway.const import REBOOT_GRACE_SECONDS  # noqa: E402
from hopeway.coordinator import HopewayCoordinator  # noqa: E402


class FakeClient:
    """Stand-in for HopewayClient."""

    host = "192.0.2.10"

    def __init__(self) -> None:
        self.reboots = 0
        self.info_calls = 0

    async def async_reboot(self) -> str:
        self.reboots += 1
        return "Rebooting in 60 seconds."

    async def async_get_info(self) -> dict:
        self.info_calls += 1
        return {"curr_battery": 100}

    async def async_get_motion(self) -> dict:
        return {}

    async def async_get_led(self) -> dict:
        return {}

    async def async_get_storage(self) -> dict:
        return {}

    async def async_get_intelligent(self) -> dict:
        return {}

    async def async_get_ini_config(self) -> dict:
        return {}


def make_coordinator() -> HopewayCoordinator:
    entry = SimpleNamespace(entry_id="entry", options={}, title="cam")
    return HopewayCoordinator(None, entry, FakeClient())


def test_async_reboot_starts_grace_period() -> None:
    coordinator = make_coordinator()
    before = time.monotonic()
    message = asyncio.run(coordinator.async_reboot())
    assert message == "Rebooting in 60 seconds."
    assert coordinator.client.reboots == 1
    assert coordinator.last_update_success is False
    assert coordinator._reboot_until >= before + REBOOT_GRACE_SECONDS


def test_polling_is_skipped_during_grace_period() -> None:
    coordinator = make_coordinator()
    coordinator._reboot_until = time.monotonic() + REBOOT_GRACE_SECONDS
    with pytest.raises(UpdateFailed, match="camera is rebooting"):
        asyncio.run(coordinator._async_update_data())
    assert coordinator.client.info_calls == 0


def test_polling_resumes_after_grace_period() -> None:
    coordinator = make_coordinator()
    coordinator._reboot_until = time.monotonic() - 1
    snapshot = asyncio.run(coordinator._async_update_data())
    assert coordinator.client.info_calls == 1
    assert snapshot.battery_level == 100
    assert coordinator._reboot_until == 0.0
