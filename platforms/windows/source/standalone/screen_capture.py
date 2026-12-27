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


class MouseClickWatcher:
    """Report the position of the next left click with a mouse hook."""

    WH_MOUSE_LL = 14
    HC_ACTION = 0
    WM_LBUTTONDOWN = 0x0201
    WM_QUIT = 0x0012

    def __init__(self) -> None:
        self.position: tuple[int, int] | None = None
        self.event = threading.Event()
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._hook = None
        self._module = None
        self._callback_ref = None
        self._proc_type = None
        self._ready = threading.Event()
        self.user32 = ctypes.windll.user32

    def _callback(self, code: int, wparam: int, lparam: int) -> int:
        if code == self.HC_ACTION and wparam == self.WM_LBUTTONDOWN:
            info = ctypes.cast(lparam, ctypes.POINTER(_MOUSEHOOKSTRUCT)).contents
            self.position = (int(info.pt.x), int(info.pt.y))
            self.event.set()
        return ctypes.windll.user32.CallNextHookEx(self._hook, code, wparam, lparam)

    def start(self) -> bool:
        """Install the hook on a thread that owns a message queue."""

        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._loop, name="mivibe-mouse", daemon=True)
        self._thread.start()
        self._ready.wait(2.0)
        return bool(self._hook)

    def _loop(self) -> None:
        message = wintypes.MSG()
        self._thread_id = ctypes.windll.kernel32.GetCurrentThreadId()
        # A low level hook needs a message queue on the installing thread.
        ctypes.windll.user32.PeekMessageW(
            ctypes.byref(message), None, 0, 0, 0x0001
        )
        self._module = ctypes.windll.kernel32.GetModuleHandleW(None)
        self._proc_type = ctypes.WINFUNCTYPE(
            ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM
        )
        self._callback_ref = self._proc_type(self._callback)
        self.user32.SetWindowsHookExW.argtypes = (
            ctypes.c_int,
            self._proc_type,
            wintypes.HINSTANCE,
            wintypes.DWORD,
        )
        self.user32.SetWindowsHookExW.restype = wintypes.HHOOK
        self._hook = self.user32.SetWindowsHookExW(
            self.WH_MOUSE_LL, self._callback_ref, self._module, 0
        )
        self._ready.set()
        if not self._hook:
            return
        while not self.event.is_set():
            result = self.user32.GetMessageW(
                ctypes.byref(message), None, 0, 0
            )
            if result <= 0:
                break
            self.user32.TranslateMessage(ctypes.byref(message))
            self.user32.DispatchMessageW(ctypes.byref(message))

    def stop(self) -> None:
        if self._hook:
            ctypes.windll.user32.UnhookWindowsHookEx(self._hook)
            self._hook = None
        if self._thread_id:
            ctypes.windll.user32.PostThreadMessageW(
                self._thread_id, self.WM_QUIT, 0, 0
            )
            self._thread_id = 0

    def wait(self, timeout: float) -> tuple[int, int] | None:
        if not self.event.wait(timeout):
            return None
        return self.position


class _MOUSEHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
    ]


def capture_click_position(
    timeout: float = DEFAULT_TIMEOUT_S,
    position: Callable[[], tuple[int, int]] = cursor_position,
    button_pressed: Callable[[], bool] = mouse_button_pressed,
    sleep: Callable[[float], None] = time.sleep,
    watcher: MouseClickWatcher | None = None,
) -> dict:
    """Wait for a click and return the position of the pointer.

    The wait ends when the user clicks.  When the time runs out, the last
    known position is returned so the action still gets a usable point.
    """

    limit = max(0.0, float(timeout))
    if watcher is None:
        watcher = MouseClickWatcher()
    hooked = watcher.start()

    if hooked:
        try:
            captured = watcher.wait(limit)
        finally:
            watcher.stop()
        if captured is not None:
            return {"x": captured[0], "y": captured[1], "captured": True}
        # The hook was running but nobody clicked in time.
        last = position()
        return {"x": last[0], "y": last[1], "captured": False}

    # The hook is not available, so the button state is polled instead.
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
