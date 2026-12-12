"""Minimal async ONVIF client used for the camera reboot command.

The HW-263 answers an ONVIF device service on TCP ``16161`` even though
``GetIpcInfo`` reports ``onvif: false``.  The service accepts anonymous
requests and implements ``tds:SystemReboot``.  Only that one operation is
implemented here, using the standard library only.

Verified on hardware (firmware ``0.1.3567-20230524``): the camera answers
``HTTP 200`` with ``Rebooting in 60 seconds.`` and drops off the network
about one second later for roughly 15-30 seconds.  The message text is a
canned string; the reboot itself starts immediately.
"""

from __future__ import annotations

import asyncio
import html
import re

try:  # package import inside Home Assistant
    from .const import MAX_RESPONSE_BYTES, ONVIF_DEVICE_SERVICE_PATH, ONVIF_PORT
except ImportError:  # direct import from tools/tests without the HA package
    from const import (  # type: ignore[no-redef]
        MAX_RESPONSE_BYTES,
        ONVIF_DEVICE_SERVICE_PATH,
        ONVIF_PORT,
    )

#: How long to wait for the ONVIF endpoint.  The camera replies in well under
#: a second, but it may be busy encoding video when the button is pressed.
REBOOT_TIMEOUT = 10.0

#: SOAP body for ``tds:SystemReboot``.  No WS-Security header is needed: the
#: camera's device service accepts anonymous calls for this operation.
REBOOT_BODY = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope"'
    ' xmlns:tds="http://www.onvif.org/ver10/device/wsdl">'
    "<soap:Body><tds:SystemReboot/></soap:Body>"
    "</soap:Envelope>"
)


class OnvifError(Exception):
    """Base class for ONVIF reboot errors."""


class OnvifConnectionError(OnvifError):
    """The ONVIF device service could not be reached."""


class OnvifProtocolError(OnvifError):
    """The ONVIF device service returned an error or malformed response."""


def build_reboot_request(host: str, port: int = ONVIF_PORT) -> bytes:
    """Return the raw HTTP/1.1 request for ``tds:SystemReboot``."""

    body = REBOOT_BODY.encode("utf-8")
    head = (
        f"POST {ONVIF_DEVICE_SERVICE_PATH} HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        "Content-Type: application/soap+xml; charset=utf-8\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n"
        "\r\n"
    ).encode("ascii")
    return head + body


def parse_http_response(raw: bytes) -> tuple[int, str]:
    """Split a raw HTTP response into ``(status_code, body_text)``."""

    head, separator, body = raw.partition(b"\r\n\r\n")
    if not separator:
        raise OnvifProtocolError("ONVIF endpoint returned an incomplete HTTP response")

    status_line = head.split(b"\r\n", 1)[0].decode("latin-1", "replace").strip()
    parts = status_line.split()
    if len(parts) < 2 or not parts[0].startswith("HTTP/"):
        raise OnvifProtocolError(f"invalid HTTP status line: {status_line!r}")
    try:
        status = int(parts[1])
    except ValueError as err:
        raise OnvifProtocolError(f"invalid HTTP status code: {parts[1]!r}") from err

    return status, body.decode("utf-8", "replace")


def _soap_text(body: str, tag: str) -> str | None:
    """Return the text of the first ``tag`` element, regardless of prefix."""

    match = re.search(
        rf"<[\w.-]+:{tag}\b[^>]*>(.*?)</[\w.-]+:{tag}>|<{tag}\b[^>]*>(.*?)</{tag}>",
        body,
        re.S,
    )
    if not match:
        return None
    text = re.sub(r"<[^>]+>", " ", match.group(1) or match.group(2) or "")
    return " ".join(html.unescape(text).split()) or None


def parse_reboot_response(status: int, body: str) -> str:
    """Validate a ``SystemReboot`` response and return the camera message."""

    if status == 401:
        raise OnvifProtocolError(
            "ONVIF device service requires authentication for SystemReboot"
        )

    if "Fault" in body:
        reason = _soap_text(body, "Text") or _soap_text(body, "Reason")
        raise OnvifProtocolError(reason or "ONVIF SystemReboot returned a SOAP fault")

    if status != 200:
        raise OnvifProtocolError(f"ONVIF SystemReboot returned HTTP {status}")

    if "SystemRebootResponse" not in body:
        raise OnvifProtocolError("ONVIF response is not a SystemRebootResponse")

    return _soap_text(body, "Message") or "reboot requested"


async def async_system_reboot(
    host: str,
    port: int = ONVIF_PORT,
    timeout: float = REBOOT_TIMEOUT,
) -> str:
    """Ask the camera to reboot and return its acknowledgement message.

    The call returns as soon as the camera acknowledges the request.  The
    camera goes offline immediately afterwards, so callers must not expect
    any further response on this connection.
    """

    request = build_reboot_request(host, port)
    writer: asyncio.StreamWriter | None = None
    try:
        try:
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port), timeout=timeout
            )
        except (asyncio.TimeoutError, TimeoutError, OSError) as err:
            raise OnvifConnectionError(
                f"cannot connect to ONVIF endpoint {host}:{port}: {err}"
            ) from err

        writer.write(request)
        await writer.drain()

        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        buffer = bytearray()
        while len(buffer) < MAX_RESPONSE_BYTES:
            remaining = deadline - loop.time()
            if remaining <= 0:
                break
            try:
                chunk = await asyncio.wait_for(reader.read(4096), timeout=remaining)
            except (asyncio.TimeoutError, TimeoutError):
                break
            if not chunk:
                break
            buffer.extend(chunk)

        if not buffer:
            raise OnvifProtocolError("ONVIF endpoint returned an empty response")

        status, body = parse_http_response(bytes(buffer))
        return parse_reboot_response(status, body)

    except OnvifError:
        raise
    except (asyncio.TimeoutError, TimeoutError, OSError) as err:
        raise OnvifConnectionError(f"ONVIF I/O error: {err}") from err
    finally:
        if writer is not None:
            writer.close()
            try:
                await writer.wait_closed()
            except (asyncio.TimeoutError, TimeoutError, OSError):
                pass
