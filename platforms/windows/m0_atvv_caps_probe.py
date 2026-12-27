"""Validate the ATVV command round trip over a cached GATT service.

The uncached discovery fails while the Windows HID child holds the remote,
but the cached service still exposes ATVV.  This probe proves whether the
cached characteristics can actually carry a command and receive its answer,
which is what decides if a cached fallback is usable.

Usage:
    .venv\\Scripts\\python.exe m0_atvv_caps_probe.py [address]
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

from bridges.xiaomi.atvv_record import (  # noqa: E402
    GET_CAPS_V10,
    VOICE_AUDIO_UUID,
    VOICE_CONTROL_UUID,
    VOICE_SERVICE_UUID,
    VOICE_TX_UUID,
    bytes_buffer,
    parse_caps,
)

from winrt.windows.devices.bluetooth.genericattributeprofile import (  # noqa: E402
    GattWriteOption,
)


async def main() -> int:
    address = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("MIVIBE_REMOTE_ADDRESS", "")
    value = int(address.replace(":", ""), 16)
    device = await BluetoothLEDevice.from_bluetooth_address_async(value)
    if device is None:
        print("RESULT device not found", flush=True)
        return 1
    print(f"device={device.name} status={device.connection_status}", flush=True)

    result = await device.get_gatt_services_with_cache_mode_async(
        BluetoothCacheMode.CACHED
    )
    print(f"cached discovery status={result.status}", flush=True)
    service = next(
        (
            item
            for item in result.services
            if str(item.uuid).casefold() == VOICE_SERVICE_UUID
        ),
        None,
    )
    if service is None:
        print("RESULT ATVV service missing from cache", flush=True)
        return 1
    chars_result = await service.get_characteristics_with_cache_mode_async(
        BluetoothCacheMode.CACHED
    )
    print(f"cached characteristics status={chars_result.status}", flush=True)
    chars = {str(item.uuid).casefold(): item for item in chars_result.characteristics}
    for uuid in (VOICE_TX_UUID, VOICE_AUDIO_UUID, VOICE_CONTROL_UUID):
        if uuid not in chars:
            print(f"RESULT characteristic missing: {uuid}", flush=True)
            return 1

    tx = chars[VOICE_TX_UUID]
    audio = chars[VOICE_AUDIO_UUID]
    answers: asyncio.Queue[bytes] = asyncio.Queue()

    def on_tx(_sender, args):
        payload = bytearray(args.characteristic_value)
        answers.put_nowait(bytes(payload))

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
        token = tx.remove_value_changed(token)

    caps = parse_caps(answer)
    print(f"RX {answer.hex('-')} caps={caps}", flush=True)
    if caps is None:
        print("RESULT answer is not a CAPS frame", flush=True)
        return 1
    print("RESULT cached path works", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
