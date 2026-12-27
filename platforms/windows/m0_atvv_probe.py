"""Standalone ATVV GATT discovery probe (no HID tap involved).

Usage:
    .venv\\Scripts\\python.exe m0_atvv_probe.py [address]

Prints the result of the GATT service discovery so the ATVV path can be
compared with and without the Frida HID tap attached.
"""

from __future__ import annotations

import asyncio
import os
import sys

os.environ.setdefault("REMOTE_BRIDGE_XIAOMI_HID_TAP_PORT", "30684")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "source"))

from winrt.windows.devices.bluetooth import BluetoothLEDevice  # noqa: E402

from bridges.xiaomi.atvv_record import discover_atvv  # noqa: E402


async def main() -> int:
    address = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MIVIBE_REMOTE_ADDRESS", "")
    parts = address.split(":")
    value = int("".join(parts), 16)
    print(f"probing address={address}", flush=True)
    device = await BluetoothLEDevice.from_bluetooth_address_async(value)
    if device is None:
        print("RESULT device not found", flush=True)
        return 1
    print(f"device={device.name} status={device.connection_status}", flush=True)
    for attempt in range(1, 4):
        try:
            service, chars = await discover_atvv(device)
        except Exception as exc:
            print(f"attempt {attempt}: FAILED {type(exc).__name__}: {exc}", flush=True)
            await asyncio.sleep(2.0)
            continue
        print(
            f"attempt {attempt}: OK service={service.uuid} chars={sorted(chars)}",
            flush=True,
        )
        return 0
    print("RESULT all attempts failed", flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
