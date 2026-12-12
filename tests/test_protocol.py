"""Offline tests for the Hopeway protocol helpers."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hopeway")
)

import protocol as protocol_module  # noqa: E402
from protocol import (  # noqa: E402
    HopewayAuthError,
    HopewayConnectionError,
    HopewayProtocolError,
    build_payload,
    decode_base64_text,
    password_proof,
    validate_response,
)


def test_password_proof_default_password() -> None:
    assert password_proof("123") == "E6D0987AA437D1C4F8177C683036938B"


def test_build_payload_uses_compact_json_and_crlf_delimiter() -> None:
    raw = build_payload("GetIpcInfo", 0x10, "123", msg_type=0)
    assert raw.endswith(b"\r\n\r\n")
    payload = json.loads(raw[:-4].decode("utf-8"))
    assert payload == {
        "msg_index": 16,
        "msg_name": "GetIpcInfo",
        "ipc_pwd": "E6D0987AA437D1C4F8177C683036938B",
        "msg_type": 0,
    }


def test_decode_base64_ssid() -> None:
    assert decode_base64_text("ZXhhbXBsZS0yLjRH") == "example-2.4G"


def test_decode_base64_rejects_invalid() -> None:
    assert decode_base64_text("not base64!") is None


def test_validate_success() -> None:
    assert validate_response({"ret": 0, "msg_name": "GetIpcInfo"})["ret"] == 0


def test_validate_legacy_success() -> None:
    assert validate_response({"ret": 200})["ret"] == 200


def test_validate_auth_error() -> None:
    with pytest.raises(HopewayAuthError, match="passwrod error"):
        validate_response({"ret": 19000, "ret_desc": "passwrod error"})


def test_validate_protocol_error() -> None:
    with pytest.raises(HopewayProtocolError, match="ret=123"):
        validate_response({"ret": 123, "ret_desc": "bad"})


def test_validate_non_object() -> None:
    with pytest.raises(HopewayProtocolError):
        validate_response([])


def test_async_reboot_delegates_to_onvif(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: dict[str, object] = {}

    async def fake_reboot(host: str, port: int, timeout: float) -> str:
        calls.update(host=host, port=port, timeout=timeout)
        return "Rebooting in 60 seconds."

    monkeypatch.setattr(protocol_module, "async_system_reboot", fake_reboot)
    client = protocol_module.HopewayClient(
        "192.0.2.10", timeout=3.0, onvif_port=16161
    )
    assert asyncio.run(client.async_reboot()) == "Rebooting in 60 seconds."
    assert calls == {"host": "192.0.2.10", "port": 16161, "timeout": 3.0}


def test_async_reboot_maps_connection_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_reboot(host: str, port: int, timeout: float) -> str:
        raise protocol_module.OnvifConnectionError("no route to host")

    monkeypatch.setattr(protocol_module, "async_system_reboot", fake_reboot)
    with pytest.raises(HopewayConnectionError, match="no route to host"):
        asyncio.run(protocol_module.HopewayClient("192.0.2.10").async_reboot())


def test_async_reboot_maps_protocol_error(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_reboot(host: str, port: int, timeout: float) -> str:
        raise protocol_module.OnvifProtocolError("SOAP fault")

    monkeypatch.setattr(protocol_module, "async_system_reboot", fake_reboot)
    with pytest.raises(HopewayProtocolError, match="SOAP fault"):
        asyncio.run(protocol_module.HopewayClient("192.0.2.10").async_reboot())
