"""Detailed BLE service discovery probe for the Xiaomi remote (POC_027A).

Compares cached and uncached service discovery and a direct service request,
so a Windows-side "unresolved services" failure can be told apart from an
ATVV-specific problem.

Usage:
    .venv\\Scripts\\python.exe m0_gatt_probe.py [address]
"""

from __future__ import annotations

import asyncio
import os
import sys

os.environ.setdefault("REMOTE_BRIDGE_XIAOMI_HID_TAP_PORT", "30684")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "source"))

from winrt.windows.devices.bluetooth import (  # noqa: E402
    BluetoothCacheMode,
    BluetoothLEDevice,
)

VOICE_SERVICE_UUID = "ab5e0001-5a21-4f05-bc7d-af01f617b664"


async def main() -> int:
    address = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MIVIBE_REMOTE_ADDRESS", "")
    value = int(address.replace(":", ""), 16)
    device = await BluetoothLEDevice.from_bluetooth_address_async(value)
    if device is None:
        print("RESULT device not found", flush=True)
        return 1
    print(f"device={device.name} status={device.connection_status}", flush=True)

    for mode_name, mode in (
        ("CACHED", BluetoothCacheMode.CACHED),
        ("UNCACHED", BluetoothCacheMode.UNCACHED),
    ):
        try:
            result = await device.get_gatt_services_with_cache_mode_async(mode)
        except Exception as exc:
            print(f"{mode_name}: raised {type(exc).__name__}: {exc}", flush=True)
            continue
        uuids = [str(item.uuid) for item in result.services]
        print(f"{mode_name}: status={result.status} services={uuids}", flush=True)

    try:
        service = await device.get_gatt_service_async(VOICE_SERVICE_UUID)
    except Exception as exc:
        print(f"DIRECT: raised {type(exc).__name__}: {exc}", flush=True)
        return 1
    if service is None:
        print("DIRECT: service not found", flush=True)
        return 1
    chars = await service.get_characteristics_async()
    print(f"DIRECT: OK characteristics={[str(item.uuid) for item in chars]}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
