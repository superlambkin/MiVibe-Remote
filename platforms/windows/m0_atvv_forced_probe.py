"""Fetch the ATVV characteristics one by one (POC_027A).

Enumerating every characteristic of the ATVV service fails with status 3
(InvalidParameter) while the Windows HID child holds the remote.  Asking for
one UUID at a time often succeeds, and the service access request is
mandatory on Windows 11 before any characteristic operation.

Usage:
    .venv\\Scripts\\python.exe m0_atvv_forced_probe.py [address]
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
    GattWriteOption,
)

from bridges.xiaomi.atvv_record import (  # noqa: E402
    GET_CAPS_V10,
    VOICE_AUDIO_UUID,
    VOICE_CONTROL_UUID,
    VOICE_SERVICE_UUID,
    VOICE_TX_UUID,
    bytes_buffer,
    parse_caps,
)


async def main() -> int:
    address = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MIVIBE_REMOTE_ADDRESS", "")
    value = int(address.replace(":", ""), 16)
    device = await BluetoothLEDevice.from_bluetooth_address_async(value)
    if device is None:
        print("RESULT device not found", flush=True)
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

    found = {}
    for uuid in (VOICE_TX_UUID, VOICE_AUDIO_UUID, VOICE_CONTROL_UUID):
        result = await service.get_characteristics_for_uuid_with_cache_mode_async(
            uuid_module.UUID(uuid), BluetoothCacheMode.UNCACHED
        )
        items = list(result.characteristics) if result.characteristics else []
        print(
            f"  {uuid} -> status={result.status} count={len(items)}"
            + (f" properties={items[0].characteristic_properties}" if items else ""),
            flush=True,
        )
        if items:
            found[uuid] = items[0]

    if VOICE_TX_UUID not in found:
        print("RESULT TX characteristic unavailable", flush=True)
        return 1

    tx = found[VOICE_TX_UUID]
    answers: asyncio.Queue[bytes] = asyncio.Queue()

    def on_tx(_sender, args):
        answers.put_nowait(bytes(bytearray(args.characteristic_value)))

    token = tx.add_value_changed(on_tx)
    try:
        status = await tx.write_value_with_option_async(
            bytes_buffer(GET_CAPS_V10), GattWriteOption.WRITE_WITHOUT_RESPONSE
        )
        print(f"TX GET_CAPS status={status}", flush=True)
        if int(status) != 0:
            print("RESULT write failed", flush=True)
            return 1
        try:
            answer = await asyncio.wait_for(answers.get(), timeout=8.0)
        except asyncio.TimeoutError:
            print("RESULT no answer within 8s", flush=True)
            return 1
    finally:
        tx.remove_value_changed(token)

    caps = parse_caps(answer)
    print(f"RX {answer.hex('-')} caps={caps}", flush=True)
    if caps is None:
        print("RESULT answer is not a CAPS frame", flush=True)
        return 1
    print("RESULT per-UUID access works", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
