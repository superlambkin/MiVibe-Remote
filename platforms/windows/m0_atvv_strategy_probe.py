"""Try every characteristic lookup strategy against the ATVV service.

The upstream MiVibe Remote code asks for the characteristics with an
explicit cache mode, which returns InvalidParameter on this machine.  This
probe compares the strategies Windows exposes:

  A  service.get_characteristics_async()                     (no cache mode)
  B  service.get_characteristics_for_uuid_async(uuid)        (no cache mode)
  C  service.get_characteristics_with_cache_mode_async(CACHED)
  D  after request_access_async() -> C

Usage:
    .venv\\Scripts\\python.exe m0_atvv_strategy_probe.py [address]
"""

from __future__ import annotations

import asyncio
import os
import sys
import uuid as uuid_module

os.environ.setdefault("REMOTE_BRIDGE_XIAOMI_HID_TAP_PORT", "30684")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "source"))

from winrt.windows.devices.bluetooth import (  # noqa: E402
    BluetoothCacheMode,
    BluetoothLEDevice,
)

from bridges.xiaomi.atvv_record import (  # noqa: E402
    VOICE_AUDIO_UUID,
    VOICE_CONTROL_UUID,
    VOICE_SERVICE_UUID,
    VOICE_TX_UUID,
)


async def report(label: str, service, uuids) -> bool:
    try:
        result = await service.get_characteristics_async()
    except Exception as exc:
        print(f"{label}: raised {type(exc).__name__}: {exc}", flush=True)
        return False
    items = list(result.characteristics) if result.characteristics else []
    print(f"{label}: status={result.status} count={len(items)}", flush=True)
    return bool(items)


async def report_one(label: str, service, uuid_value: str) -> bool:
    try:
        result = await service.get_characteristics_for_uuid_async(
            uuid_module.UUID(uuid_value)
        )
    except Exception as exc:
        print(f"{label}: raised {type(exc).__name__}: {exc}", flush=True)
        return False
    items = list(result.characteristics) if result.characteristics else []
    print(f"{label}: status={result.status} count={len(items)}", flush=True)
    return bool(items)


async def main() -> int:
    address = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MIVIBE_REMOTE_ADDRESS", "")
    value = int(address.replace(":", ""), 16)
    device = await BluetoothLEDevice.from_bluetooth_address_async(value)
    if device is None:
        print("RESULT device not found", flush=True)
        return 1

    services = await device.get_gatt_services_with_cache_mode_async(
        BluetoothCacheMode.UNCACHED
    )
    service = next(
        (
            item
            for item in services.services
            if str(item.uuid).casefold() == VOICE_SERVICE_UUID
        ),
        None,
    )
    if service is None:
        print("RESULT ATVV service missing", flush=True)
        return 1

    print("--- A: get_characteristics_async() ---", flush=True)
    await report("A", service, None)

    print("--- B: get_characteristics_for_uuid_async() ---", flush=True)
    for uuid_value in (VOICE_TX_UUID, VOICE_AUDIO_UUID, VOICE_CONTROL_UUID):
        await report_one(f"B {uuid_value[-8:]}", service, uuid_value)

    print("--- C: get_characteristics_with_cache_mode_async(CACHED) ---", flush=True)
    result = await service.get_characteristics_with_cache_mode_async(
        BluetoothCacheMode.CACHED
    )
    items = list(result.characteristics) if result.characteristics else []
    print(f"C: status={result.status} count={len(items)}", flush=True)

    print("--- D: request_access_async() then C ---", flush=True)
    access = await service.request_access_async()
    print(f"D access status={access}", flush=True)
    result = await service.get_characteristics_with_cache_mode_async(
        BluetoothCacheMode.CACHED
    )
    items = list(result.characteristics) if result.characteristics else []
    print(f"D: status={result.status} count={len(items)}", flush=True)

    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
