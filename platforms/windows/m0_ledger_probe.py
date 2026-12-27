"""Resolve the remote through the Windows pairing ledger (POC_027 path).

POC_027 reached the ATVV characteristics by listing the WinRT pairing
ledger and restoring the device with BluetoothLEDevice.from_id_async.
A bare from_bluetooth_address_async object gets AccessDenied from
request_access_async on this machine, which is why the upstream MiVibe
Remote code fails here.

Usage:
    .venv\\Scripts\\python.exe m0_ledger_probe.py [address]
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
from winrt.windows.devices.enumeration import DeviceInformation  # noqa: E402

from bridges.xiaomi.atvv_record import VOICE_SERVICE_UUID  # noqa: E402


async def main() -> int:
    address = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MIVIBE_REMOTE_ADDRESS", "")
    wanted = address.replace(":", "").lower()
    print(f"looking for {address} in the pairing ledger", flush=True)

    selector = BluetoothLEDevice.get_device_selector()
    devices = await DeviceInformation.find_all_async(selector, [])
    print(f"ledger entries: {len(devices)}", flush=True)
    for info in devices:
        print(f"  name={info.name!r} id={info.id}", flush=True)

    target = next(
        (info for info in devices if info.id and info.id.lower().endswith(wanted)),
        None,
    )
    if target is None:
        target = next(
            (info for info in devices if info.name and "小米" in info.name),
            None,
        )
    if target is None:
        print("RESULT remote not present in the ledger", flush=True)
        return 1

    print(f"restoring from_id_async: {target.name!r} {target.id}", flush=True)
    device = await BluetoothLEDevice.from_id_async(target.id)
    if device is None:
        print("RESULT from_id_async returned None", flush=True)
        return 1
    print(f"device={device.name} status={device.connection_status}", flush=True)

    services = await device.get_gatt_services_with_cache_mode_async(
        BluetoothCacheMode.UNCACHED
    )
    print(f"services status={services.status}", flush=True)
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

    access = await service.request_access_async()
    print(f"request_access status={access}", flush=True)

    result = await service.get_characteristics_with_cache_mode_async(
        BluetoothCacheMode.UNCACHED
    )
    items = list(result.characteristics) if result.characteristics else []
    print(f"characteristics status={result.status} count={len(items)}", flush=True)
    for item in items:
        print(f"  {item.uuid} properties={item.characteristic_properties}", flush=True)
    if not items:
        print("RESULT ledger path did not unlock the characteristics", flush=True)
        return 1
    print("RESULT ledger path unlocked the ATVV characteristics", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
