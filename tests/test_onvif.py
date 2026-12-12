"""Offline tests for the ONVIF reboot client."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hopeway")
)

from onvif import (  # noqa: E402
    OnvifConnectionError,
    OnvifProtocolError,
    async_system_reboot,
    build_reboot_request,
    parse_http_response,
    parse_reboot_response,
)

REBOOT_OK = (
    b"HTTP/1.1 200 OK\r\n"
    b"Server: gSOAP/2.8\r\n"
    b"Content-Type: application/soap+xml; charset=utf-8\r\n"
    b"Content-Length: 322\r\n"
    b"Connection: close\r\n"
    b"\r\n"
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<SOAP-ENV:Envelope xmlns:SOAP-ENV="http://www.w3.org/2003/05/soap-envelope"'
    b' xmlns:tds="http://www.onvif.org/ver10/device/wsdl">'
    b"<SOAP-ENV:Body><tds:SystemRebootResponse>"
    b"<tds:Message>Rebooting in 60 seconds.</tds:Message>"
    b"</tds:SystemRebootResponse></SOAP-ENV:Body></SOAP-ENV:Envelope>"
)

REBOOT_FAULT = (
    b"HTTP/1.1 500 Internal Server Error\r\n"
    b"Content-Type: application/soap+xml; charset=utf-8\r\n"
    b"Content-Length: 400\r\n"
    b"Connection: close\r\n"
    b"\r\n"
    b'<?xml version="1.0" encoding="UTF-8"?>'
    b'<SOAP-ENV:Envelope xmlns:SOAP-ENV="http://www.w3.org/2003/05/soap-envelope">'
    b"<SOAP-ENV:Body><SOAP-ENV:Fault>"
    b"<SOAP-ENV:Reason><SOAP-ENV:Text>Action not supported</SOAP-ENV:Text>"
    b"</SOAP-ENV:Reason></SOAP-ENV:Fault></SOAP-ENV:Body></SOAP-ENV:Envelope>"
)

UNAUTHORIZED = (
    b"HTTP/1.1 401 Unauthorized\r\n"
    b"Content-Length: 0\r\n"
    b"Connection: close\r\n"
    b"\r\n"
)


def test_build_reboot_request_targets_device_service() -> None:
    raw = build_reboot_request("192.0.2.10")
    head, body = raw.split(b"\r\n\r\n", 1)
    assert head.startswith(b"POST /onvif/device_service HTTP/1.1")
    assert b"Host: 192.0.2.10:16161" in head
    assert b"Content-Type: application/soap+xml" in head
    assert b"Content-Length: " in head
    assert b"<tds:SystemReboot/>" in body
    assert b"wsse:Security" not in body


def test_build_reboot_request_honours_custom_port() -> None:
    raw = build_reboot_request("192.0.2.10", port=8000)
    assert b"Host: 192.0.2.10:8000" in raw


def test_parse_http_response_splits_head_and_body() -> None:
    status, body = parse_http_response(REBOOT_OK)
    assert status == 200
    assert "SystemRebootResponse" in body


def test_parse_http_response_rejects_garbage() -> None:
    with pytest.raises(OnvifProtocolError, match="incomplete HTTP response"):
        parse_http_response(b"not http at all")


def test_parse_reboot_response_extracts_message() -> None:
    status, body = parse_http_response(REBOOT_OK)
    assert parse_reboot_response(status, body) == "Rebooting in 60 seconds."


def test_parse_reboot_response_accepts_empty_message() -> None:
    body = (
        '<SOAP-ENV:Envelope xmlns:SOAP-ENV="http://www.w3.org/2003/05/soap-envelope"'
        ' xmlns:tds="http://www.onvif.org/ver10/device/wsdl">'
        "<SOAP-ENV:Body><tds:SystemRebootResponse/></SOAP-ENV:Body>"
        "</SOAP-ENV:Envelope>"
    )
    assert parse_reboot_response(200, body) == "reboot requested"


def test_parse_reboot_response_reports_fault_reason() -> None:
    with pytest.raises(OnvifProtocolError, match="Action not supported"):
        parse_reboot_response(500, REBOOT_FAULT.split(b"\r\n\r\n", 1)[1].decode())


def test_parse_reboot_response_reports_unauthorized() -> None:
    with pytest.raises(OnvifProtocolError, match="requires authentication"):
        parse_reboot_response(401, "")


def test_parse_reboot_response_rejects_foreign_response() -> None:
    with pytest.raises(OnvifProtocolError, match="SystemRebootResponse"):
        parse_reboot_response(200, "<Envelope><Body>something else</Body></Envelope>")


async def _serve_once(response: bytes) -> tuple[asyncio.AbstractServer, int, dict]:
    """Start a one-shot HTTP server and return (server, port, captured)."""

    captured: dict = {}

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
        captured["request"] = await reader.read(65536)
        if response:
            writer.write(response)
            await writer.drain()
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    return server, port, captured


def test_async_system_reboot_success() -> None:
    async def run() -> tuple[str, bytes]:
        server, port, captured = await _serve_once(REBOOT_OK)
        async with server:
            message = await async_system_reboot("127.0.0.1", port, timeout=5)
        return message, captured["request"]

    message, request = asyncio.run(run())
    assert message == "Rebooting in 60 seconds."
    assert b"<tds:SystemReboot/>" in request


def test_async_system_reboot_raises_on_fault() -> None:
    async def run() -> None:
        server, port, _ = await _serve_once(REBOOT_FAULT)
        async with server:
            await async_system_reboot("127.0.0.1", port, timeout=5)

    with pytest.raises(OnvifProtocolError, match="Action not supported"):
        asyncio.run(run())


def test_async_system_reboot_raises_on_unauthorized() -> None:
    async def run() -> None:
        server, port, _ = await _serve_once(UNAUTHORIZED)
        async with server:
            await async_system_reboot("127.0.0.1", port, timeout=5)

    with pytest.raises(OnvifProtocolError, match="requires authentication"):
        asyncio.run(run())


def test_async_system_reboot_raises_on_empty_response() -> None:
    async def run() -> None:
        server, port, _ = await _serve_once(b"")
        async with server:
            await async_system_reboot("127.0.0.1", port, timeout=5)

    with pytest.raises(OnvifProtocolError, match="empty response"):
        asyncio.run(run())


def test_async_system_reboot_connection_refused() -> None:
    async def run() -> int:
        server = await asyncio.start_server(lambda r, w: None, "127.0.0.1", 0)
        port = server.sockets[0].getsockname()[1]
        server.close()
        await server.wait_closed()
        return port

    port = asyncio.run(run())
    with pytest.raises(OnvifConnectionError):
        asyncio.run(async_system_reboot("127.0.0.1", port, timeout=2))
