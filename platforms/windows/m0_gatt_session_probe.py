"""Open a GattSession before touching the ATVV characteristics.

POC_027 (MiController, bleak) reached the ATVV characteristics on this
machine, while the upstream MiVibe Remote code does not.  The difference
is that bleak creates a GattSession for the paired device id and keeps the
connection alive, while a bare BluetoothLEDevice object gets AccessDenied
from request_access_async.

This probe creates the session first and then lists the ATVV
characteristics.

Usage:
    .venv\\Scripts\\python.exe m0_gatt_session_probe.py [address]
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
from winrt.windows.devices.bluetooth.genericattributeprofile import (  # noqa: E402
    GattSession,
    GattSessionStatus,
)

from bridges.xiaomi.atvv_record import (  # noqa: E402
    VOICE_AUDIO_UUID,
    VOICE_CONTROL_UUID,
    VOICE_SERVICE_UUID,
    VOICE_TX_UUID,
)


async def main() -> int:
    address = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MIVIBE_REMOTE_ADDRESS", "")
    value = int(address.replace(":", ""), 16)
    device = await BluetoothLEDevice.from_bluetooth_address_async(value)
    if device is None:
        print("RESULT device not found", flush=True)
        return 1
    print(f"device={device.name} id={device.bluetooth_device_id}", flush=True)

    session = await GattSession.from_device_id_async(device.bluetooth_device_id)
    print(
        f"session status={session.session_status} "
        f"can_maintain={session.can_maintain_connection}",
        flush=True,
    )
    session.maintain_connection = True
    print("maintain_connection=True requested", flush=True)

    for _ in range(20):
        if session.session_status == GattSessionStatus.ACTIVE:
            break
        await asyncio.sleep(0.5)
    print(f"session status now={session.session_status}", flush=True)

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
        for uuid_value in (VOICE_TX_UUID, VOICE_AUDIO_UUID, VOICE_CONTROL_UUID):
            one = await service.get_characteristics_for_uuid_async(
                uuid_module.UUID(uuid_value)
            )
            found = list(one.characteristics) if one.characteristics else []
            print(f"  per-uuid {uuid_value}: status={one.status} count={len(found)}", flush=True)
        print("RESULT GattSession did not unlock the characteristics", flush=True)
        return 1

    print("RESULT GattSession unlocked the ATVV characteristics", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
