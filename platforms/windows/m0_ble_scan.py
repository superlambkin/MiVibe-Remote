"""Scan for nearby BLE devices to check whether the remote still advertises.

A remote that is asleep, out of battery or connected to the phone stops
advertising, and every GATT operation then fails with "unresolved
services".

Usage:
    .venv\\Scripts\\python.exe m0_ble_scan.py [seconds]
"""

from __future__ import annotations

import asyncio
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "source"))

from winrt.windows.devices.bluetooth import (  # noqa: E402
    BluetoothLEDevice,
)
from winrt.windows.devices.bluetooth.advertisement import (  # noqa: E402
    BluetoothLEAdvertisementWatcher,
)
from winrt.windows.foundation import (  # noqa: E402
    Event,
    IAsyncAction,
)


async def main() -> int:
    duration = float(sys.argv[1]) if len(sys.argv) > 1 else 12.0
    found: dict[str, int] = {}
    loop = asyncio.get_running_loop()

    watcher = BluetoothLEAdvertisementWatcher()
    watcher.scanning_mode = (
        BluetoothLEAdvertisementWatcherScanningMode.ACTIVE
    )

    def on_received(sender, args):
        name = args.advertisement.local_name or ""
        if name:
            found[name] = found.get(name, 0) + 1

    token = watcher.received.add_callback(on_received)

    def on_stopped(sender, args):
        loop.call_soon_threadsafe(lambda: None)

    stop_token = watcher.stopped.add_callback(on_stopped)

    async def stop_after():
        await asyncio.sleep(duration)

    watcher.start()
    try:
        await stop_after()
    finally:
        watcher.stop()
        watcher.received.remove_callback(token)
        watcher.stopped.remove_callback(stop_token)

    print(f"scanned {duration:.0f}s, {len(found)} named devices:", flush=True)
    for name, count in sorted(found.items()):
        print(f"  {name} x{count}", flush=True)
    target = [name for name in found if "小米" in name or "Xiaomi" in name]
    if target:
        print(f"RESULT remote is advertising: {target}", flush=True)
        return 0
    print("RESULT remote NOT found in advertisements", flush=True)
    return 1


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
