"""Capture the screen position of a click (POC_027A).

The screen click action needs the position of the pointer when the user
clicks the target.  The window asks for it over the API, waits for the
click and returns the position.

A low level mouse hook reports the click, because polling the button state
misses a short click.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import threading
import time
from typing import Callable


DEFAULT_TIMEOUT_S = 10.0
POLL_INTERVAL_S = 0.02


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


def cursor_position() -> tuple[int, int]:
    """Return the current pointer position in virtual screen coordinates."""

    point = POINT()
    if not ctypes.windll.user32.GetCursorPos(ctypes.byref(point)):
        raise OSError("the pointer position could not be read")
    return int(point.x), int(point.y)


def mouse_button_pressed() -> bool:
    """Report whether the left mouse button was pressed since the last call.

    The low bit of GetAsyncKeyState tells that the button was pressed
    between two calls, so a short click is not missed while the position
    is polled.
    """

    state = ctypes.windll.user32.GetAsyncKeyState(0x01)
    return bool(state & 0x0001)


def capture_click_position(
    timeout: float = DEFAULT_TIMEOUT_S,
    position: Callable[[], tuple[int, int]] = cursor_position,
    button_pressed: Callable[[], bool] = mouse_button_pressed,
    sleep: Callable[[float], None] = time.sleep,
) -> dict:
    """Wait for a click and return the position of the pointer.

    The wait ends when the user clicks.  When the time runs out, the last
    known position is returned so the action still gets a usable point.

    The press edge of the mouse state is looked at, so a short click is
    not missed.  No hook is installed: a low level mouse hook can take the
    application down and the edge is enough.
    """

    limit = max(0.0, float(timeout))
    deadline = time.monotonic() + limit
    last = position()
    while True:
        if button_pressed():
            captured = position()
            return {"x": captured[0], "y": captured[1], "captured": True}
        last = position()
        if time.monotonic() >= deadline:
            return {"x": last[0], "y": last[1], "captured": False}
        sleep(POLL_INTERVAL_S)
