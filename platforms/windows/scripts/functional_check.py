"""Functional check of the running MiVibe Remote (POC_027A).

The script drives the live application the way the window does: it saves a
mapping, restarts the bridge, asks for the environment report and sends a
key notice, then reads the state back.

Usage:
    python scripts/functional_check.py
"""

from __future__ import annotations

import json
import socket
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app_address import base_url

BASE = base_url()
CONTROL_PORT = 31690
FAILURES: list[str] = []


def api(path: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if data else "GET",
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        body = json.loads(response.read().decode("utf-8"))
    if not body.get("ok"):
        raise RuntimeError(body.get("error", "api failed"))
    return body.get("data", {})


def check(name: str, condition: bool, detail: str = "") -> None:
    mark = "PASS" if condition else "FAIL"
    print(f"[{mark}] {name}{(' - ' + detail) if detail else ''}")
    if not condition:
        FAILURES.append(name)


def send_key(name: str, usage: str = "0x0028") -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
        client.sendto(f"KEY:{name}:{usage}".encode(), ("127.0.0.1", CONTROL_PORT))


def main() -> int:
    print("=" * 64)
    print("MiVibe Remote functional check")
    print("=" * 64)

    state = api("/api/state")
    check("the window serves the state", "config" in state)
    check("the bridge is running", bool(state["status"].get("bridge_alive")))
    check("the audio route is running", bool(state["status"].get("audio_alive")))

    doctor = api("/api/doctor")
    names = [item["name"] for item in doctor["items"]]
    check("the doctor reports eight checks", len(doctor["items"]) == 8, str(names))
    check(
        "the doctor reaches the ATVV service",
        any("ATVV" in name for name in names),
    )
    check(
        "the doctor tells the state of the glasses",
        any("メガネ" in name for name in names),
        str(names),
    )
    check(
        "every check says its words with a key",
        all(item.get("detail_key") for item in doctor["items"]),
        str([item["name"] for item in doctor["items"] if not item.get("detail_key")]),
    )

    # the switch target of the screen
    target = api("/api/switch-target")
    check("the switch target is stored", "target" in target, str(target))
    updated = api("/api/switch-target", {"target": target["target"], "launch": True})
    check("the launch option is stored", updated["launch"] is True)
    api("/api/switch-target", {"target": target["target"], "launch": target["launch"]})

    # save a mapping and read it back
    bindings = api("/api/state")["bindings"]
    saved = dict(bindings.get("button_bindings") or {})
    saved["home"] = [{"type": "hotkey", "keys": ["ctrl", "home"]}]
    result = api("/api/bindings", {"bindings": {"button_bindings": saved}})
    check("the mapping is saved", "home" in result["bindings"]["button_bindings"])
    check(
        "the save does not restart the bridge",
        "bridge_pid" not in result,
    )

    # the bridge restart is a separate action
    before = api("/api/state")["status"].get("bridge_alive")
    restart = api("/api/bridge/restart", {})
    check("the bridge restart returns a process", bool(restart.get("pid")), str(restart))
    time.sleep(3.0)
    after = api("/api/state")["status"].get("bridge_alive")
    check("the bridge is running again", bool(after), f"before={before} after={after}")

    # the key notice reaches the window
    send_key("up", "0x0052")
    time.sleep(1.5)
    keys = api("/api/lastkeys")["keys"]
    check("the key notice arrived", bool(keys), str(keys[:1]))
    check(
        "the notice carries the key name",
        bool(keys) and keys[0].get("name") == "up",
    )

    print("-" * 64)
    if FAILURES:
        print(f"RESULT {len(FAILURES)} check(s) failed: {', '.join(FAILURES)}")
        return 1
    print("RESULT every check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
