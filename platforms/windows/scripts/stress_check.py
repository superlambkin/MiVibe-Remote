"""The program does not crash when it is used (POC_027A).

The screen of the program is used again and again, and the answers come
in while the program is busy.  This script asks the answers many times
in a row, sends the keys of the remote, and watches the program, so a
crash is seen at once.
"""

from __future__ import annotations

import json
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path


# The answers that are asked again and again.
ROUTES = (
    "/api/state",
    "/api/presets",
    "/api/foreground",
    "/api/lastkeys",
    "/api/switch-target",
    "/api/glass/config",
    "/api/voice/devices",
)

# The port the bridge sends its notices to.
CONTROL_PORT = 31690


def base_url() -> str:
    """The address of the window that is running."""

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from app_address import base_url as address

    return address()


def ask(base: str, path: str) -> tuple[int, float]:
    """Ask one answer and say what came back and how long it took."""

    started = time.perf_counter()
    try:
        with urllib.request.urlopen(f"{base}{path}", timeout=15) as response:
            body = response.read()
            status = response.getcode()
    except urllib.error.HTTPError as exc:
        body = b""
        status = exc.code
    except Exception as exc:  # noqa: BLE001 - the report says it
        body = str(exc).encode()
        status = 0
    return status, (time.perf_counter() - started) * 1000


def send_keys(count: int) -> None:
    """Send the notices of the remote, the way the bridge does."""

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
        for index in range(count):
            client.sendto(f"KEY:up:0x{0x52 + index % 8:04X}".encode(), ("127.0.0.1", CONTROL_PORT))
            time.sleep(0.01)


def main() -> int:
    base = base_url()
    rounds = 20
    print("=" * 72)
    print(f"MiVibe Remote stress check ({base})")
    print("=" * 72)

    failures: list[str] = []
    slowest = 0.0
    answers = 0

    # The notices of the remote come in while the answers are asked.
    keys = threading.Thread(target=send_keys, args=(200,), daemon=True)
    keys.start()

    for round_number in range(rounds):
        for path in ROUTES:
            status, ms = ask(base, path)
            answers += 1
            slowest = max(slowest, ms)
            if status not in (200,):
                failures.append(f"{path} -> {status}")

    keys.join(timeout=5)

    print(f"answers={answers} rounds={rounds} slowest={slowest:.1f}ms")
    if failures:
        print(f"RESULT {len(failures)} answers failed: {failures[:5]}")
        return 1
    print("RESULT the program answered every time")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
