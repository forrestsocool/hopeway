"""Data coordinator for the Hopeway camera integration."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    REBOOT_GRACE_SECONDS,
    SD_STATUS_NAMES,
    SD_STATUS_NO_CARD,
    SD_STATUS_UNKNOWN,
)
from .protocol import (
    HopewayAuthError,
    HopewayClient,
    HopewayConnectionError,
    HopewayError,
    decode_base64_text,
)

_LOGGER = logging.getLogger(__name__)


@dataclass(slots=True)
class HopewaySnapshot:
    """Normalized snapshot of one camera poll."""

    info: dict[str, Any] = field(default_factory=dict)
    motion: dict[str, Any] = field(default_factory=dict)
    led: dict[str, Any] = field(default_factory=dict)
    storage: dict[str, Any] = field(default_factory=dict)
    intelligent: dict[str, Any] = field(default_factory=dict)
    ini: dict[str, Any] = field(default_factory=dict)

    @property
    def battery_level(self) -> int | None:
        value = self.info.get("curr_battery")
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @property
    def motion_detection(self) -> bool:
        value = self.motion.get("motion_detect")
        if value is None:
            value = self.info.get("motion_detect", False)
        return bool(value)

    @property
    def alarm_voice(self) -> bool:
        value = self.motion.get("alarm_voice")
        if value is None:
            value = self.info.get("alarm_voice", False)
        return bool(value)

    @property
    def infrared_led(self) -> bool:
        try:
            return bool(int(self.led.get("infrared_led", 0)))
        except (TypeError, ValueError):
            return False

    @property
    def indicator_led(self) -> bool:
        try:
            return bool(int(self.led.get("indicator_led", 0)))
        except (TypeError, ValueError):
            return False

    @property
    def ir_cut(self) -> bool:
        try:
            return bool(int(self.ini.get("ircut_reverse", 0)))
        except (TypeError, ValueError):
            return False

    @property
    def motion_sensitivity(self) -> int | None:
        try:
            return int(self.motion.get("sensitivity"))
        except (TypeError, ValueError):
            return None

    @property
    def sd_card_status(self) -> int:
        try:
            return int(self.storage.get("card_status", SD_STATUS_UNKNOWN))
        except (TypeError, ValueError):
            return SD_STATUS_UNKNOWN

    @property
    def sd_card_status_name(self) -> str:
        status = self.sd_card_status
        return SD_STATUS_NAMES.get(status, "unknown")

    @property
    def has_sd_card(self) -> bool:
        return self.sd_card_status != SD_STATUS_NO_CARD

    @property
    def wifi_ssid(self) -> str | None:
        return decode_base64_text(self.info.get("sta_essid"))

    @property
    def ip_address(self) -> str | None:
        value = self.info.get("ipc_ip")
        return str(value) if value else None

    @property
    def mac_address(self) -> str | None:
        value = self.info.get("ipc_mac")
        return str(value).lower() if value else None

    @property
    def firmware_version(self) -> str | None:
        value = self.info.get("ipc_version")
        return str(value) if value else None

    @property
    def model(self) -> str:
        value = self.info.get("ipc_module")
        return str(value) if value else "HW-263"

    @property
    def display_name(self) -> str | None:
        value = self.info.get("ipc_name")
        if not isinstance(value, str) or not value or "\ufffd" in value:
            return None
        return value


class HopewayCoordinator(DataUpdateCoordinator[HopewaySnapshot]):
    """Poll a camera and serialize all control commands."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: HopewayClient,
    ) -> None:
        self.client = client
        self.entry = entry
        self._reboot_until = 0.0
        scan_interval = int(
            entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
        )
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN} {entry.title}",
            update_interval=timedelta(seconds=scan_interval),
            config_entry=entry,
            always_update=False,
        )

    async def _async_update_data(self) -> HopewaySnapshot:
        if self._reboot_until:
            if time.monotonic() < self._reboot_until:
                # The camera was rebooted on purpose and is expected to be
                # offline.  Do not touch the network (and do not let HA log a
                # connection error) until the grace period is over.
                raise UpdateFailed("camera is rebooting")
            self._reboot_until = 0.0

        try:
            info = await self.client.async_get_info()
        except HopewayAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except HopewayConnectionError as err:
            raise UpdateFailed(f"camera is unreachable: {err}") from err
        except HopewayError as err:
            raise UpdateFailed(f"camera error: {err}") from err

        snapshot = HopewaySnapshot(info=info)
        optional_queries = (
            ("motion", self.client.async_get_motion),
            ("led", self.client.async_get_led),
            ("storage", self.client.async_get_storage),
            ("intelligent", self.client.async_get_intelligent),
            ("ini", self.client.async_get_ini_config),
        )
        for attribute, query in optional_queries:
            try:
                setattr(snapshot, attribute, await query())
            except HopewayAuthError as err:
                raise ConfigEntryAuthFailed(str(err)) from err
            except HopewayError as err:
                # A firmware revision may not expose every optional block.
                # Keep the camera online and leave only those entities unknown.
                _LOGGER.debug("optional %s query failed: %s", attribute, err)

        return snapshot

    async def async_set_motion_detection(self, enabled: bool) -> None:
        await self.client.async_set_motion_detection(enabled)
        self.data.motion["motion_detect"] = bool(enabled)
        self.async_update_listeners()
        await self.async_request_refresh()

    async def async_set_alarm_voice(self, enabled: bool) -> None:
        await self.client.async_set_alarm_voice(enabled)
        self.data.motion["alarm_voice"] = bool(enabled)
        self.async_update_listeners()
        await self.async_request_refresh()

    async def async_set_infrared_led(self, enabled: bool) -> None:
        await self.client.async_set_infrared_led(enabled)
        self.data.led["infrared_led"] = 1 if enabled else 0
        self.async_update_listeners()
        await self.async_request_refresh()

    async def async_set_indicator_led(self, enabled: bool) -> None:
        await self.client.async_set_indicator_led(enabled)
        self.data.led["indicator_led"] = 1 if enabled else 0
        self.async_update_listeners()
        await self.async_request_refresh()

    async def async_set_ir_cut(self, enabled: bool) -> None:
        await self.client.async_set_ir_cut(enabled)
        self.data.ini["ircut_reverse"] = 1 if enabled else 0
        self.async_update_listeners()
        await self.async_request_refresh()

    async def async_reboot(self) -> str:
        """Reboot the camera and mark the entities unavailable until it is back.

        The camera leaves the network immediately after acknowledging the
        request.  Polling is suspended for :data:`REBOOT_GRACE_SECONDS` so the
        expected downtime does not produce connection errors in the HA log;
        the regular poll interval brings the entities back afterwards.
        """

        message = await self.client.async_reboot()
        self._reboot_until = time.monotonic() + REBOOT_GRACE_SECONDS
        # Mark the entities unavailable without logging: the next scheduled
        # refresh during the grace period is skipped by _async_update_data.
        self.last_update_success = False
        self.async_update_listeners()
        return message
