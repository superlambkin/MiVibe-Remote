"""Log the keys that the remote injects (POC_027A).

The script installs the same low level keyboard hook that the settings
window uses to record a shortcut.  It prints every combination it sees.

The keys are not swallowed, so the recorder of the window keeps working
while the script listens.  Use --block to swallow them instead, which is
useful when the injection would otherwise reach the window of the user.

Usage:
    .venv\\Scripts\\python.exe log_injected_keys.py [seconds] [--block]
"""

from __future__ import annotations

import ctypes
import os
import sys
import time


sys.path.insert(
    0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "source")
)

from bridges.xiaomi.xiaomi_settings import KeyboardShortcutCapture  # noqa: E402
from ctypes import wintypes  # noqa: E402


class KbdLlHookStruct(ctypes.Structure):
    """The structure the low level keyboard hook receives."""

    _fields_ = [
        ("vk_code", wintypes.DWORD),
        ("scan_code", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
    ]


class _ThreadSafeRoot:
    """Stand in for the tk root of the settings window.

    The capture class posts its result through root.after, which only works
    on the main thread.  The hook runs on its own thread, so the result is
    collected directly here.
    """

    def after(self, _delay: int, callback) -> None:
        callback()


def main() -> int:
    arguments = [value for value in sys.argv[1:] if not value.startswith("--")]
    block = "--block" in sys.argv
    duration = float(arguments[0]) if arguments else 60.0
    root = _ThreadSafeRoot()

    captured: list[dict] = []
    errors: list[str] = []
    total = 0

    def on_result(result: dict) -> None:
        # The hook runs on its own thread, so the result is only queued here
        # and printed from the main loop.
        captured.append(result)

    def on_error(message: str) -> None:
        errors.append(message)

    capture = KeyboardShortcutCapture(root, on_result, on_error)
    if not block:
        # Let the keys reach the windows, so the recorder of the window can
        # run at the same time.
        capture.blocked_vks = set()
        original_callback = capture._callback

        def _pass_through(code, wparam, lparam):
            user32 = ctypes.windll.user32
            info = ctypes.cast(lparam, ctypes.POINTER(KbdLlHookStruct)).contents
            if info.flags & KeyboardShortcutCapture.LLKHF_INJECTED:
                return int(user32.CallNextHookEx(capture.hook, code, wparam, lparam))
            is_down = int(wparam) in (
                KeyboardShortcutCapture.WM_KEYDOWN,
                KeyboardShortcutCapture.WM_SYSKEYDOWN,
            )
            if is_down:
                modifier = KeyboardShortcutCapture.MODIFIERS.get(int(info.vk_code))
                if modifier:
                    item = {
                        "token": modifier[0],
                        "label": modifier[1],
                        "vk": int(info.vk_code),
                    }
                    capture.active_modifiers[int(info.vk_code)] = item
                    capture.modifier_history.setdefault(int(info.vk_code), item)
                elif not capture.captured:
                    modifiers = capture._modifier_items()
                    tokens = [item["token"] for item in modifiers]
                    tokens.append(capture.key_token(int(info.vk_code)))
                    capture.captured = True
                    capture._notify_result(
                        capture.make_result(
                            tokens,
                            int(info.vk_code),
                            int(info.scan_code),
                            int(info.flags),
                            modifiers,
                        )
                    )
            return int(user32.CallNextHookEx(capture.hook, code, wparam, lparam))

        capture._callback = _pass_through

    capture.start()
    print(
        f"listening for {duration:.0f}s "
        f"({'blocking' if block else 'pass through'}), press the remote button now",
        flush=True,
    )

    deadline = time.time() + duration
    while time.time() < deadline:
        while captured:
            result = captured.pop(0)
            total += 1
            tokens = "+".join(result.get("tokens", []))
            print(f"CAPTURED {tokens}", flush=True)
        while errors:
            print(f"ERROR {errors.pop(0)}", flush=True)
        time.sleep(0.02)

    capture.cancel()

    if not total and not errors:
        print("RESULT nothing was captured")
        return 1
    print(f"RESULT captured {total} combination(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
