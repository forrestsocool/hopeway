#!/usr/bin/env python3
"""Read-only probe for a Hopeway HW-263 camera on TCP 51503.

Run from the repository root:

    python tools/probe.py 192.168.1.205 --password 123
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "custom_components" / "hopeway")
)

from protocol import HopewayClient, HopewayError  # noqa: E402


async def _main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("host")
    parser.add_argument("--port", type=int, default=51503)
    parser.add_argument("--password", default="123")
    parser.add_argument("--timeout", type=float, default=5.0)
    args = parser.parse_args()

    client = HopewayClient(
        args.host, password=args.password, port=args.port, timeout=args.timeout
    )
    try:
        for label, query in (
            ("info", client.async_get_info),
            ("motion", client.async_get_motion),
            ("led", client.async_get_led),
            ("storage", client.async_get_storage),
            ("intelligent", client.async_get_intelligent),
        ):
            try:
                result = await query()
            except HopewayError as err:
                print(f"=== {label}: ERROR {err}")
                continue
            print(f"=== {label}")
            print(json.dumps(result, indent=2, ensure_ascii=False))
    finally:
        await client.async_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_main()))
