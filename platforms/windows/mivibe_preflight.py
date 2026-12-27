"""POC_027A preflight check for the MiVibe Remote Windows runtime.

Reports every runtime precondition in one shot so the hardware E2E run
does not fail halfway through a manual checklist.

Usage:
    .venv\\Scripts\\python.exe mivibe_preflight.py

Exit code: 0 when every required item is ready, 1 otherwise.
Output is intentionally ASCII-only (CP936 console).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "source"
sys.path.insert(0, str(SOURCE))

OK = "[OK]"
NG = "[NG]"
WA = "[!!]"


def report(name: str, ok: bool, detail: str = "", warn: bool = False) -> bool:
    mark = OK if ok else (WA if warn else NG)
    line = f"{mark} {name}"
    if detail:
        line = f"{line} - {detail}"
    print(line, flush=True)
    return ok


def check_gadget() -> bool:
    try:
        from bridges.xiaomi import hid_tap_runtime as runtime
    except Exception as exc:  # pragma: no cover - defensive
        return report("frida gadget asset", False, f"import failed: {exc}")
    available = runtime.gadget_archive_available()
    archive = runtime.gadget_archive_path()
    detail = str(archive.name) if available else "archive missing or sha256 mismatch"
    return report("frida gadget asset", available, detail)


def check_rc003() -> bool:
    try:
        from bridges.xiaomi.hid_report_tap import find_rc003_hidogatt_host_pid
    except Exception as exc:  # pragma: no cover - defensive
        return report("RC003 HID host", False, f"import failed: {exc}")
    pid = find_rc003_hidogatt_host_pid()
    if pid is None:
        return report(
            "RC003 HID host",
            False,
            "not found - pair the remote and reconnect it",
        )
    return report("RC003 HID host", True, f"WUDFHost pid={pid}")


def text_mode_enabled() -> bool:
    """Whether the ASR text injection path is enabled in the live config."""

    config_path = (
        Path(os.environ.get("APPDATA", str(Path.home())))
        / "MiVibeRemote"
        / "xiaomi.json"
    )
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    return bool((config.get("voice") or {}).get("text_mode"))


def check_config() -> bool:
    appdata = Path(os.environ.get("APPDATA", str(Path.home()))) / "MiVibeRemote"
    config_path = appdata / "xiaomi.json"
    keys_path = appdata / "xiaomi_keys.json"
    if not config_path.is_file():
        report("config file", False, f"missing: {config_path}")
        return False
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except Exception as exc:
        report("config file", False, f"unreadable: {exc}")
        return False
    voice = config.get("voice") or {}
    text_mode = bool(voice.get("text_mode"))
    address = config.get("address", "?")
    report("config file", True, f"address={address}")
    report("voice.text_mode", text_mode, "asr text injection " + ("enabled" if text_mode else "disabled"))
    bindings = 0
    if keys_path.is_file():
        try:
            keys = json.loads(keys_path.read_text(encoding="utf-8"))
            bindings = len(keys.get("button_bindings") or {})
        except Exception:
            bindings = 0
    else:
        report("key bindings file", False, f"missing: {keys_path}")
    report("key bindings file", bindings > 0, f"{bindings} bindings")
    return text_mode and bindings > 0


def check_asr() -> bool:
    url = "http://127.0.0.1:9000/health"
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            code = response.getcode()
    except urllib.error.HTTPError as exc:
        return report("ASR backend", False, f"health http {exc.code}")
    except Exception as exc:
        return report(
            "ASR backend",
            False,
            "not reachable - run: mivibe.bat asr",
        )
    return report("ASR backend", code == 200, f"health {code}")


def check_cable() -> bool:
    try:
        import sounddevice as sd
    except Exception as exc:
        return report("VB-CABLE", False, f"sounddevice unavailable: {exc}", warn=True)
    try:
        names = [device["name"] for device in sd.query_devices()]
    except Exception as exc:
        return report("VB-CABLE", False, f"device query failed: {exc}", warn=True)
    has_cable = any("CABLE" in name.upper() for name in names)
    if has_cable:
        return report("VB-CABLE", True, "virtual microphone available")
    if text_mode_enabled():
        # The ASR text injection path needs no virtual microphone, so the
        # missing driver is a warning rather than a blocker.
        report(
            "VB-CABLE",
            True,
            "not installed - the ASR text injection path is the one in use",
        )
        return True
    return report(
        "VB-CABLE",
        False,
        "not installed - the ASR text injection path is the only usable one",
        warn=True,
    )


def main() -> int:
    print("=" * 64)
    print("MiVibe Remote preflight (POC_027A)")
    print("=" * 64)
    results = [
        check_gadget(),
        check_rc003(),
        check_config(),
        check_asr(),
        check_cable(),
    ]
    print("-" * 64)
    if all(results):
        print("RESULT: ready for the hardware E2E run")
        return 0
    print("RESULT: not ready - fix the [!] / [NG] items above first")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
