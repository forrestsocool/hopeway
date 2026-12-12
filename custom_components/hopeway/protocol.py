"""Async client for the Hopeway local JSON protocol on TCP 51503.

Reboot is the one operation that does not use this protocol: the camera
implements ``tds:SystemReboot`` on its ONVIF device service (TCP 16161), which
is handled by :mod:`onvif`.

The camera speaks a simple, undocumented request/response protocol:

* connect to TCP 51503;
* write one compact JSON object followed by ``\\r\\n\\r\\n``;
* read a JSON object back (the camera does not append a delimiter and keeps
  the connection open, so the client stops as soon as a complete object has
  been decoded);
* close the connection.

Every request carries ``msg_name``, ``msg_index`` and the camera-local
password proof in ``ipc_pwd``.  The proof is
``MD5("GuE^T!#(*dfgh58" + password).upper()``.  The factory default password
is ``123``.

Only the operations used by the Home Assistant integration are implemented.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
from typing import Any

try:  # package import inside Home Assistant
    from .const import (
        CMD_GET_INTELLIGENT_CONF,
        CMD_GET_IPC_INI_CONFIG,
        CMD_GET_IPC_INFO,
        CMD_GET_MD_SWITCH,
        CMD_GET_MINI_IPC_LED,
        CMD_GET_SD_RECORD,
        CMD_SET_IPC_INI_CONFIG,
        CMD_SET_MD_SWITCH,
        CMD_SET_MINI_IPC_LED,
        DEFAULT_PASSWORD,
        DEFAULT_PORT,
        INFO_TYPE_ALL,
        MAX_RESPONSE_BYTES,
        ONVIF_PORT,
        PASSWORD_SALT,
        REQUEST_TIMEOUT,
    )
    from .onvif import (
        OnvifConnectionError,
        OnvifError,
        OnvifProtocolError,
        async_system_reboot,
    )
except ImportError:  # direct import from tools/tests without the HA package
    from const import (  # type: ignore[no-redef]
        CMD_GET_INTELLIGENT_CONF,
        CMD_GET_IPC_INI_CONFIG,
        CMD_GET_IPC_INFO,
        CMD_GET_MD_SWITCH,
        CMD_GET_MINI_IPC_LED,
        CMD_GET_SD_RECORD,
        CMD_SET_IPC_INI_CONFIG,
        CMD_SET_MD_SWITCH,
        CMD_SET_MINI_IPC_LED,
        DEFAULT_PASSWORD,
        DEFAULT_PORT,
        INFO_TYPE_ALL,
        MAX_RESPONSE_BYTES,
        ONVIF_PORT,
        PASSWORD_SALT,
        REQUEST_TIMEOUT,
    )
    from onvif import (  # type: ignore[no-redef]
        OnvifConnectionError,
        OnvifError,
        OnvifProtocolError,
        async_system_reboot,
    )

_LOGGER = logging.getLogger(__name__)


class HopewayError(Exception):
    """Base class for Hopeway protocol errors."""


class HopewayConnectionError(HopewayError):
    """The camera could not be reached or closed the connection."""


class HopewayAuthError(HopewayError):
    """The camera rejected the local password."""


class HopewayProtocolError(HopewayError):
    """The camera returned malformed data or an error result."""


def password_proof(password: str) -> str:
    """Return the camera-local password proof.

    The vendor app passes the password to a native helper, but the helper is
    just an MD5 over a fixed salt plus the password.  The result is upper-case
    hexadecimal.
    """

    return hashlib.md5(f"{PASSWORD_SALT}{password}".encode("utf-8")).hexdigest().upper()


def build_payload(
    msg_name: str,
    msg_index: int,
    password: str,
    **fields: Any,
) -> bytes:
    """Build the exact bytes written to the camera for one request."""

    payload: dict[str, Any] = {
        "msg_index": msg_index,
        "msg_name": msg_name,
        "ipc_pwd": password_proof(password),
    }
    payload.update(fields)
    encoded = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    return encoded.encode("utf-8") + b"\r\n\r\n"


def decode_base64_text(value: Any) -> str | None:
    """Decode a base64 string used for SSIDs and similar camera fields."""

    if not isinstance(value, str) or not value:
        return None
    padded = value + "=" * (-len(value) % 4)
    try:
        raw = base64.b64decode(padded, validate=True)
    except (ValueError, TypeError):
        return None
    for encoding in ("utf-8", "gb18030"):
        try:
            text = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        if text.isprintable():
            return text
    return None


def validate_response(data: Any) -> dict[str, Any]:
    """Validate a decoded camera response and normalize its result code."""

    if not isinstance(data, dict):
        raise HopewayProtocolError("camera returned a non-object JSON response")

    if "ret" not in data:
        # A few older commands omit ret on success.  Keep them usable, but do
        # not hide an explicit error.
        return data

    try:
        ret = int(data["ret"])
    except (TypeError, ValueError) as err:
        raise HopewayProtocolError(f"invalid camera result code: {data['ret']!r}") from err

    if ret in (0, 200):
        return data

    message = str(data.get("ret_desc") or data.get("msg") or f"camera error {ret}")
    if ret == 19000:
        raise HopewayAuthError(message)
    raise HopewayProtocolError(f"{message} (ret={ret})")


class HopewayClient:
    """A minimal async client for one Hopeway camera."""

    def __init__(
        self,
        host: str,
        password: str = DEFAULT_PASSWORD,
        port: int = DEFAULT_PORT,
        *,
        timeout: float = REQUEST_TIMEOUT,
        onvif_port: int = ONVIF_PORT,
    ) -> None:
        self.host = host
        self.port = port
        self.password = password
        self.timeout = timeout
        self.onvif_port = onvif_port
        self._lock = asyncio.Lock()

    async def async_request(
        self,
        msg_name: str,
        msg_index: int,
        **fields: Any,
    ) -> dict[str, Any]:
        """Send one request and return the validated response object."""

        payload = build_payload(msg_name, msg_index, self.password, **fields)
        async with self._lock:
            return await self._async_exchange(payload)

    async def _async_exchange(self, payload: bytes) -> dict[str, Any]:
        writer: asyncio.StreamWriter | None = None
        try:
            try:
                reader, writer = await asyncio.wait_for(
                    asyncio.open_connection(self.host, self.port),
                    timeout=self.timeout,
                )
            except (TimeoutError, OSError) as err:
                raise HopewayConnectionError(
                    f"cannot connect to {self.host}:{self.port}: {err}"
                ) from err

            writer.write(payload)
            await writer.drain()

            buffer = bytearray()
            loop = asyncio.get_running_loop()
            deadline = loop.time() + self.timeout

            while len(buffer) < MAX_RESPONSE_BYTES:
                remaining = deadline - loop.time()
                if remaining <= 0:
                    break
                try:
                    chunk = await asyncio.wait_for(reader.read(4096), timeout=remaining)
                except TimeoutError:
                    break
                if not chunk:
                    break
                buffer.extend(chunk)
                try:
                    decoded = json.loads(buffer.decode("utf-8", errors="replace"))
                except json.JSONDecodeError:
                    continue
                return validate_response(decoded)

            if not buffer:
                raise HopewayProtocolError("camera returned an empty response")

            try:
                decoded = json.loads(buffer.decode("utf-8", errors="replace"))
            except json.JSONDecodeError as err:
                raise HopewayProtocolError(
                    f"camera returned incomplete JSON: {buffer[:160]!r}"
                ) from err
            return validate_response(decoded)

        except HopewayError:
            raise
        except (TimeoutError, OSError) as err:
            raise HopewayConnectionError(f"camera I/O error: {err}") from err
        finally:
            if writer is not None:
                writer.close()
                try:
                    await writer.wait_closed()
                except (TimeoutError, OSError):
                    pass

    async def async_get_info(self) -> dict[str, Any]:
        """Return the full device/network/battery status block."""

        return await self.async_request(
            "GetIpcInfo", CMD_GET_IPC_INFO, msg_type=INFO_TYPE_ALL
        )

    async def async_get_motion(self) -> dict[str, Any]:
        """Return motion-detection switch, sensitivity and schedule."""

        return await self.async_request(
            "GetMdSwitch", CMD_GET_MD_SWITCH, **{"from": 0}
        )

    async def async_get_led(self) -> dict[str, Any]:
        """Return IR/indicator LED state."""

        return await self.async_request("GetMiniIpcLed", CMD_GET_MINI_IPC_LED)

    async def async_get_storage(self) -> dict[str, Any]:
        """Return SD-card and recording state."""

        return await self.async_request("GetSdRecord", CMD_GET_SD_RECORD)

    async def async_get_intelligent(self) -> dict[str, Any]:
        """Return smart motion/tracking settings."""

        return await self.async_request(
            "GetIntelligentConf", CMD_GET_INTELLIGENT_CONF
        )

    async def async_get_ini_config(self) -> dict[str, Any]:
        """Return the camera INI configuration block.

        This block contains ``ircut_reverse``, the camera's IR-Cut control
        field, along with day/night thresholds and other low-level settings.
        """

        return await self.async_request("GetIpcIniConfig", CMD_GET_IPC_INI_CONFIG)

    async def async_set_ir_cut(self, enabled: bool) -> dict[str, Any]:
        """Set the camera's IR-Cut filter control.

        The vendor firmware exposes the physical filter through the
        ``ircut_reverse`` INI field.  ``1`` and ``0`` are the two positions
        reported by ``GetIpcIniConfig``.
        """

        return await self.async_request(
            "SetIpcIniConfig", CMD_SET_IPC_INI_CONFIG, ircut_reverse=1 if enabled else 0
        )

    async def async_set_motion_detection(self, enabled: bool) -> dict[str, Any]:
        """Enable or disable motion-triggered alarms."""

        return await self.async_request(
            "SetMdSwitch", CMD_SET_MD_SWITCH, motion_detect=bool(enabled)
        )

    async def async_set_alarm_voice(self, enabled: bool) -> dict[str, Any]:
        """Enable or disable the camera's alarm voice/siren."""

        return await self.async_request(
            "SetMdSwitch", CMD_SET_MD_SWITCH, alarm_voice=bool(enabled)
        )

    async def async_set_infrared_led(self, enabled: bool) -> dict[str, Any]:
        """Turn the IR illuminator on or off."""

        return await self.async_request(
            "SetMiniIpcLed", CMD_SET_MINI_IPC_LED, infrared_led=1 if enabled else 0
        )

    async def async_set_indicator_led(self, enabled: bool) -> dict[str, Any]:
        """Turn the status/indicator LED on or off."""

        return await self.async_request(
            "SetMiniIpcLed", CMD_SET_MINI_IPC_LED, indicator_led=1 if enabled else 0
        )

    async def async_test_connection(self) -> dict[str, Any]:
        """Validate the host, port and password."""

        return await self.async_get_info()

    async def async_reboot(self) -> str:
        """Reboot the camera through its ONVIF device service.

        The camera acknowledges the request and then drops off the network
        for roughly 15-30 seconds.  Verified on hardware with
        ``tds:SystemReboot`` on ``http://<host>:16161/onvif/device_service``;
        no 51503 command performs a reboot on this firmware.
        """

        async with self._lock:
            try:
                return await async_system_reboot(
                    self.host, self.onvif_port, self.timeout
                )
            except OnvifConnectionError as err:
                raise HopewayConnectionError(str(err)) from err
            except OnvifProtocolError as err:
                raise HopewayProtocolError(str(err)) from err
            except OnvifError as err:
                raise HopewayError(str(err)) from err

    async def async_close(self) -> None:
        """Close resources (connections are per-request, so this is a no-op)."""
