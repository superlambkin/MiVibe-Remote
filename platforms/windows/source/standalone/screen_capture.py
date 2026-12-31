"""Capture the screen position of a click (POC_027A).

The screen click action needs the position of the pointer when the user
clicks the target.  The window asks for it over the API, waits for the
click and returns the position.

The right mouse button is watched, because the left button is already
used to press the button of the screen that starts the wait.

The click is caught with a low level mouse hook.  The state of the mouse
is not enough: a click that is made and let go between two reads is
missed, and the hook tells the exact point of the click.

The hook is only installed while the wait lasts, and it is taken away
right after the click, so it cannot take the application down.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import threading
import time
from typing import Any, Callable

from standalone import capture_overlay


DEFAULT_TIMEOUT_S = 10.0
POLL_INTERVAL_S = 0.02
# The left button is 0x01, the right button is 0x02.
VK_LBUTTON = 0x01
VK_RBUTTON = 0x02
# The high bit of the state tells that the button is held down now.
BUTTON_DOWN = 0x8000
# The low bit tells that the button was pressed since the last call.
BUTTON_PRESSED = 0x0001

WH_MOUSE_LL = 14
WM_MOUSEMOVE = 0x0200
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
HC_ACTION = 0
PM_REMOVE = 0x0001


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.POINTER(wintypes.ULONG)),
    ]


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

    state = ctypes.windll.user32.GetAsyncKeyState(VK_LBUTTON)
    return bool(state & BUTTON_PRESSED)


def right_button_state() -> int:
    """Return the state of the right mouse button.

    The high bit tells that the button is held down now, and the low bit
    tells that it was pressed since the last call.  Both have to be read
    with one call, because the low bit is cleared by the next call.
    """

    return int(ctypes.windll.user32.GetAsyncKeyState(VK_RBUTTON))


def right_button_pressed() -> bool:
    """Report whether the right mouse button was pressed since the last call.

    The right button is watched, because the left button was already used
    to press the button of the screen that starts the wait.  Reading the
    left button there would report the click on that button and not the
    click of the user on the target.
    """

    return bool(right_button_state() & BUTTON_PRESSED)


def right_button_down() -> bool:
    """Report whether the right mouse button is held down now."""

    return bool(right_button_state() & BUTTON_DOWN)


def unhook_hook(handle) -> bool:
    """Take a hook away.

    The hook has to be taken away by the thread that installed it, so
    this is only called from that thread.
    """

    if not handle:
        return False
    try:
        return bool(ctypes.windll.user32.UnhookWindowsHookEx(handle))
    except OSError:
        return False


def call_next_hook(code: int, wparam: int, lparam: int) -> int:
    """Pass the mouse on to the next hook."""

    return int(ctypes.windll.user32.CallNextHookEx(None, code, wparam, lparam))


class _Hook:
    """A low level mouse hook that reports the point of the right click.

    The hook is taken away by the thread that installed it, and the
    callback is let go only after that thread is gone.  A callback that
    is let go while the system can still call it makes the program read
    a piece of memory that is not there, and the whole application goes
    down.
    """

    def __init__(self) -> None:
        self.point: tuple[int, int] | None = None
        self.ready = threading.Event()
        self._thread: threading.Thread | None = None
        self._done = threading.Event()
        self._handle = None
        self._callback = None
        self._thread_id = 0

    def _procedure(self, code: int, wparam: int, lparam: int) -> int:
        # The hook is called by the system, so it must never raise and it
        # must not do anything that could fail.  Only the numbers of the
        # click are taken here; everything else waits for the wait.
        try:
            if code == HC_ACTION and wparam == WM_RBUTTONDOWN:
                data = ctypes.cast(lparam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                self.point = (int(data.pt.x), int(data.pt.y))
        except Exception:  # noqa: BLE001 - the hook must never raise
            pass
        try:
            return int(call_next_hook(code, wparam, lparam))
        except Exception:  # noqa: BLE001 - the hook must never raise
            return 0

    def start(self) -> bool:
        """Install the hook and run the loop that keeps it alive."""

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        procedure_type = ctypes.WINFUNCTYPE(
            ctypes.c_long,
            ctypes.c_int,
            wintypes.WPARAM,
            wintypes.LPARAM,
        )
        user32.SetWindowsHookExW.argtypes = [
            ctypes.c_int,
            procedure_type,
            wintypes.HINSTANCE,
            wintypes.DWORD,
        ]
        user32.SetWindowsHookExW.restype = wintypes.HHOOK
        user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
        user32.UnhookWindowsHookEx.restype = ctypes.c_bool
        kernel32.GetCurrentThreadId.restype = wintypes.DWORD

        # The callback has to be kept, or the system calls a piece of
        # memory that is not there any more.
        self._callback = procedure_type(self._procedure)

        def run() -> None:
            self._thread_id = int(kernel32.GetCurrentThreadId())
            # The module is left empty, because the callback belongs to this
            # program and not to a library.  With a module the system looks
            # for an exported hook procedure and does not find one.
            handle = user32.SetWindowsHookExW(
                WH_MOUSE_LL, self._callback, None, 0
            )
            self._handle = handle
            self.ready.set()
            if not handle:
                return
            message = wintypes.MSG()
            try:
                # The hook only works while the thread has a message loop.
                # The loop waits in the system, so the thread holds the
                # lock of Python as little as possible.
                while not self._done.is_set():
                    if user32.PeekMessageW(
                        ctypes.byref(message), None, 0, 0, PM_REMOVE
                    ):
                        user32.TranslateMessage(ctypes.byref(message))
                        user32.DispatchMessageW(ctypes.byref(message))
                    else:
                        time.sleep(0.005)
            finally:
                # The hook is taken away by the thread that installed it,
                # so the system cannot call the callback after this.
                unhook_hook(handle)
                self._handle = None

        self._thread = threading.Thread(
            target=run, name="mivibe-click-hook", daemon=True
        )
        self._thread.start()
        self.ready.wait(timeout=2.0)
        return bool(self._handle)

    def stop(self) -> None:
        """Take the hook away and wait for the thread to end."""

        self._done.set()
        # The thread has to be gone before the callback is let go, or the
        # system could call it after it is gone.
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None
        self._handle = None
        self._callback = None


def process_of_the_window(handle: int) -> str:
    """The name of the program that owns a window.

    The title of a window changes (the note of Obsidian, the version of
    the program), but the program does not.  So the program is what
    tells the window apart for good.
    """

    if not handle or not hasattr(ctypes, "windll"):
        return ""
    user32 = ctypes.windll.user32
    pid = wintypes.DWORD()
    try:
        if not user32.GetWindowThreadProcessId(int(handle), ctypes.byref(pid)):
            return ""
    except Exception:  # noqa: BLE001 - the window may be gone
        return ""
    from bridges.raw_input_bridge import name_of_the_process

    return name_of_the_process(int(pid.value))


def window_at(x: int, y: int) -> dict:
    """The window that is at that point of the screen.

    The class and the title of the window tell which program it is, so
    the keys can be sent to it even when another window is in front.
    The program of the window is told too, because the title changes.
    """

    if not hasattr(ctypes, "windll"):
        return {"window_class": "", "window_title": "", "window_process": ""}
    user32 = ctypes.windll.user32
    try:
        handle = user32.WindowFromPoint(ctypes.wintypes.POINT(int(x), int(y)))
    except Exception:  # noqa: BLE001 - the point may be outside the screen
        return {"window_class": "", "window_title": "", "window_process": ""}
    if not handle:
        return {"window_class": "", "window_title": "", "window_process": ""}
    # The point is often on a part of a window, so the window that owns
    # it is the one that is looked for.
    try:
        root = user32.GetAncestor(handle, 2)  # GA_ROOT
        if root:
            handle = root
    except Exception:  # noqa: BLE001 - the old window is good enough
        pass
    return {
        "window_class": _window_text(user32, handle, class_name=True),
        "window_title": _window_text(user32, handle, class_name=False),
        "window_process": process_of_the_window(handle),
    }


def _window_text(user32, handle, class_name: bool) -> str:
    """The class or the title of a window."""

    buffer = ctypes.create_unicode_buffer(512)
    if class_name:
        user32.GetClassNameW(handle, buffer, 512)
    else:
        user32.GetWindowTextW(handle, buffer, 512)
    return str(buffer.value or "")


def capture_click_position(
    timeout: float = DEFAULT_TIMEOUT_S,
    position: Callable[[], tuple[int, int]] = cursor_position,
    button_state: Callable[[], int] = right_button_state,
    sleep: Callable[[float], None] = time.sleep,
    window_of: Callable[[int, int], dict] = window_at,
) -> dict:
    """Wait for a click and return the position of the pointer.

    The wait ends when the user clicks.  When the time runs out, the last
    known position is returned so the action still gets a usable point.

    A low level mouse hook reports the point of the right click.  The
    state of the mouse is the way back, for the case that the hook cannot
    be installed.
    """

    limit = max(0.0, float(timeout))
    deadline = time.monotonic() + limit
    hook = _Hook()
    hooked = hook.start()
    try:
        # The edge of an older click is cleared first, so the wait does not
        # end at once with a click that happened before it started.
        button_state()
        was_down = bool(button_state() & BUTTON_DOWN)
        last = position()
        while True:
            if hook.point is not None:
                captured = hook.point
                return {
                    "x": captured[0],
                    "y": captured[1],
                    "captured": True,
                    "button": "right",
                    **window_of(*captured),
                }
            state = button_state()
            down = bool(state & BUTTON_DOWN)
            if down and not was_down:
                captured = position()
                return {
                    "x": captured[0],
                    "y": captured[1],
                    "captured": True,
                    "button": "right",
                    **window_of(*captured),
                }
            was_down = down
            if state & BUTTON_PRESSED:
                captured = position()
                return {
                    "x": captured[0],
                    "y": captured[1],
                    "captured": True,
                    "button": "right",
                    **window_of(*captured),
                }
            last = position()
            if time.monotonic() >= deadline:
                return {
                    "x": last[0],
                    "y": last[1],
                    "captured": False,
                    **window_of(*last),
                    "button": "right",
                }
            sleep(POLL_INTERVAL_S)
    finally:
        hook.stop()


def capture_click_position_with_countdown(
    timeout: float = DEFAULT_TIMEOUT_S,
    position: Callable[[], tuple[int, int]] = cursor_position,
    button_state: Callable[[], int] = right_button_state,
    sleep: Callable[[float], None] = time.sleep,
    window_of: Callable[[int, int], dict] = window_at,
    overlay: Callable[[float], Any] | None = None,
    instruction: str = "",
) -> dict:
    """Wait for a click while the seconds that are left are shown.

    The wait itself is the one of capture_click_position.  While it
    lasts, the overlay shows the countdown on the screen, so the user
    knows how long the wait goes on and when it ends.

    The overlay is made through the factory, which is given the whole
    wait in seconds, and it is closed on every way out, so it is never
    left behind on the screen.
    """

    limit = max(0.0, float(timeout))
    if overlay is None:
        overlay = capture_overlay.show_overlay
    # The words on the overlay are in the language of the user, so the
    # caller gives them.
    shown = overlay(limit, instruction=instruction) if instruction else overlay(limit)
    try:
        result = capture_click_position(
            timeout=limit,
            position=position,
            button_state=button_state,
            sleep=sleep,
            window_of=window_of,
        )
    finally:
        shown.close()
    try:
        result["remaining"] = int(shown.remaining())
    except Exception:  # noqa: BLE001 - the overlay is a bonus of the screen
        result["remaining"] = 0
    return result
