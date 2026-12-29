"""All the answers of the program are measured (POC_027A).

The window of the program answers through an API.  This script asks
every answer there is and says how long it took, so a slow answer is
seen before the user feels it.  The answers have to stay fast, so the
script fails when one of them is slower than the limit.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path


# The answers that are asked, with the limit of each one in milliseconds.
# The limit is the time a person does not feel as a wait.
ROUTES: tuple[tuple[str, str, dict | None, float], ...] = (
    ("GET", "/api/state", None, 300.0),
    ("GET", "/api/doctor", None, 3000.0),
    ("GET", "/api/presets", None, 300.0),
    ("GET", "/api/glass/config", None, 500.0),
    ("GET", "/api/glass/schema", None, 500.0),
    ("GET", "/api/glass/interfaces", None, 500.0),
    ("GET", "/api/glass/captures", None, 1000.0),
    ("GET", "/api/foreground", None, 300.0),
    ("GET", "/api/preset/processes", None, 500.0),
    ("GET", "/api/lastkeys", None, 300.0),
    ("GET", "/api/autostart", None, 500.0),
    ("GET", "/api/voice/devices", None, 500.0),
    ("GET", "/api/switch-target", None, 300.0),
)


def base_url() -> str:
    """The address of the window that is running."""

    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from app_address import base_url as address

    return address()


def ask(base: str, method: str, path: str, payload: dict | None) -> tuple[float, int]:
    """Ask one answer and say how long it took."""

    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        f"{base}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if data else "GET",
    )
    started = time.perf_counter()
    with urllib.request.urlopen(request, timeout=30) as response:
        body = response.read()
    return (time.perf_counter() - started) * 1000, len(body)


def main() -> int:
    base = base_url()
    print("=" * 72)
    print(f"MiVibe Remote response check ({base})")
    print("=" * 72)
    print(f"{'answer':<32} {'ms':>9} {'bytes':>8}  limit   result")

    failures: list[str] = []
    times: list[float] = []
    for method, path, payload, limit in ROUTES:
        try:
            ms, size = ask(base, method, path, payload)
        except urllib.error.HTTPError as exc:
            print(f"{path:<32} {'-':>9} {'-':>8}  {limit:>6.0f}  FAIL ({exc.code})")
            failures.append(path)
            continue
        except Exception as exc:  # noqa: BLE001 - the report says it
            print(f"{path:<32} {'-':>9} {'-':>8}  {limit:>6.0f}  FAIL ({type(exc).__name__})")
            failures.append(path)
            continue
        times.append(ms)
        ok = ms <= limit
        if not ok:
            failures.append(path)
        print(
            f"{path:<32} {ms:>9.1f} {size:>8}  {limit:>6.0f}  "
            f"{'PASS' if ok else 'FAIL (too slow)'}"
        )

    print("-" * 72)
    if times:
        print(
            f"count={len(times)} max={max(times):.1f}ms "
            f"mean={sum(times) / len(times):.1f}ms"
        )
    if failures:
        print(f"RESULT {len(failures)} answers failed: {', '.join(failures)}")
        return 1
    print("RESULT every answer came fast")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
