"""Offline tests for the Hopeway protocol helpers."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hopeway")
)

from protocol import (  # noqa: E402
    HopewayAuthError,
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
    assert decode_base64_text("Q01DQ18yLjRH") == "CMCC_2.4G"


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
