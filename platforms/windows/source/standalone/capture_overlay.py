"""Show the countdown of the click capture (POC_027A).

While the position of a click is waited for, a small window above the
others shows how many seconds are left and asks for the right click.
The window is cut from the same cloth as the one of the marker: it
stays above the other windows, clicks go through it, and it never takes
the focus away from the window of the user.

The countdown is driven by a thread of its own, so the caller keeps
working and only reads the seconds that are left.  A window can only be
destroyed by the thread that made it, so closing from another thread
asks with a message and a flag, and the thread of the window does the
rest.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import threading
import time
from typing import Callable


WS_POPUP = 0x80000000
WS_EX_TOPMOST = 0x00000008
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
SW_SHOW = 5
HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040
PM_REMOVE = 0x0001
WM_PAINT = 0x000F
WM_CLOSE = 0x0010

CLASS_NAME = "MiVibeRemoteOverlay"
# The colours are COLORREF, which keeps them as 0x00bbggrr.
BACKGROUND_COLOUR = 0x00101030  # a dark blue
TEXT_COLOUR = 0x00F0F0F0  # near white
# The window is wide enough for the words of every language, so the
# instruction is never cut off.
WIDTH = 360
HEIGHT = 170
TOP_MARGIN = 60
INSTRUCTION = "Right-click the target"
DEFAULT_GUI_FONT = 17
OPAQUE = 2
SM_CXSCREEN = 0
# The wait of the pump between the messages.  The seconds are counted
# by the clock, so the pump only has to be quick enough not to be seen.
PUMP_INTERVAL_S = 0.01

# Windows keeps the class of the window, and it keeps the address of the
# callback of the class.  So the class is registered once, and the
# callback stays alive as long as the program runs.  Registering it again
# would leave Windows with the address of a callback that is gone, and
# the program would fall over the next time a message arrives.  Every
# callback that was given to Windows is kept for ever in the list, so a
# new registration can never take the life away from an older one.
_CLASS_ATOM = 0
_CALLBACK = None
_CALLBACKS: list = []
_INSTANCE = 0
# The overlays that have a window now, named by the handle of the
# window.  The procedure of the class paints through it, because the
# same procedure answers for every window of the class.
_ACTIVE: dict[int, "Overlay"] = {}
_ACTIVE_LOCK = threading.Lock()


class _WindowClass(ctypes.Structure):
    _fields_ = [
        ("style", wintypes.UINT),
        (
            "wnd_proc",
            ctypes.WINFUNCTYPE(
                ctypes.c_long,
                wintypes.HWND,
                wintypes.UINT,
                wintypes.WPARAM,
                wintypes.LPARAM,
            ),
        ),
        ("class_extra", ctypes.c_int),
        ("window_extra", ctypes.c_int),
        ("instance", wintypes.HINSTANCE),
        ("icon", wintypes.HICON),
        ("cursor", wintypes.HANDLE),
        ("background", wintypes.HBRUSH),
        ("menu_name", wintypes.LPCWSTR),
        ("class_name", wintypes.LPCWSTR),
    ]


def _prepare(user32, gdi32, kernel32) -> None:
    """Tell the system how the handles and the messages look.

    A stand-in for the tests has no attributes to set, and it may not
    have every function at all, so every line is a little careful.
    """

    def declare(api, name, argtypes=None, restype=None):
        function = getattr(api, name, None)
        if function is None:
            # A stand-in for the tests, not the real Windows.
            return
        try:
            if argtypes is not None:
                function.argtypes = argtypes
            if restype is not None:
                function.restype = restype
        except AttributeError:
            # A bound function of a stand-in takes no attributes.
            pass

    declare(
        user32,
        "CreateWindowExW",
        argtypes=[
            wintypes.DWORD,
            wintypes.LPCWSTR,
            wintypes.LPCWSTR,
            wintypes.DWORD,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.HWND,
            wintypes.HMENU,
            wintypes.HINSTANCE,
            wintypes.LPVOID,
        ],
        restype=wintypes.HWND,
    )
    declare(user32, "RegisterClassW", argtypes=[ctypes.POINTER(_WindowClass)], restype=wintypes.ATOM)
    declare(
        user32,
        "DefWindowProcW",
        argtypes=[wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM],
        restype=ctypes.c_long,
    )
    declare(
        user32,
        "PeekMessageW",
        argtypes=[
            ctypes.POINTER(wintypes.MSG),
            wintypes.HWND,
            wintypes.UINT,
            wintypes.UINT,
            wintypes.UINT,
        ],
        restype=wintypes.BOOL,
    )
    declare(user32, "TranslateMessage", argtypes=[ctypes.POINTER(wintypes.MSG)])
    declare(user32, "DispatchMessageW", argtypes=[ctypes.POINTER(wintypes.MSG)])
    # The handle of a window is 64 bits on a 64 bit Windows, so it has to
    # be told, or it is cut in half and the window is not found.
    declare(user32, "ShowWindow", argtypes=[wintypes.HWND, ctypes.c_int], restype=ctypes.c_bool)
    declare(
        user32,
        "SetWindowPos",
        argtypes=[
            wintypes.HWND,
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ],
        restype=ctypes.c_bool,
    )
    declare(user32, "DestroyWindow", argtypes=[wintypes.HWND], restype=ctypes.c_bool)
    declare(
        user32,
        "PostMessageW",
        argtypes=[wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM],
        restype=wintypes.BOOL,
    )
    declare(user32, "GetDC", argtypes=[wintypes.HWND], restype=wintypes.HDC)
    declare(user32, "ReleaseDC", argtypes=[wintypes.HWND, wintypes.HDC], restype=ctypes.c_int)
    declare(
        user32,
        "ValidateRect",
        argtypes=[wintypes.HWND, wintypes.LPVOID],
        restype=wintypes.BOOL,
    )
    declare(user32, "GetSystemMetrics", argtypes=[ctypes.c_int], restype=ctypes.c_int)
    declare(kernel32, "GetModuleHandleW", argtypes=[wintypes.LPCWSTR], restype=wintypes.HMODULE)
    declare(gdi32, "CreateSolidBrush", argtypes=[wintypes.COLORREF], restype=wintypes.HBRUSH)
    declare(gdi32, "GetStockObject", argtypes=[ctypes.c_int], restype=wintypes.HANDLE)
    declare(gdi32, "SelectObject", argtypes=[wintypes.HDC, wintypes.HANDLE], restype=wintypes.HANDLE)
    declare(gdi32, "SetBkMode", argtypes=[wintypes.HDC, ctypes.c_int], restype=ctypes.c_int)
    declare(gdi32, "SetBkColor", argtypes=[wintypes.HDC, wintypes.COLORREF], restype=wintypes.COLORREF)
    declare(gdi32, "SetTextColor", argtypes=[wintypes.HDC, wintypes.COLORREF], restype=wintypes.COLORREF)
    declare(
        gdi32,
        "TextOutW",
        argtypes=[wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.LPCWSTR, ctypes.c_int],
        restype=wintypes.BOOL,
    )
    declare(gdi32, "Ellipse", argtypes=[wintypes.HDC, ctypes.c_int] * 5, restype=wintypes.BOOL)


def _overlay_at(hwnd) -> "Overlay | None":
    """The overlay that belongs to the window, if there is one now."""

    with _ACTIVE_LOCK:
        return _ACTIVE.get(int(hwnd))


def _screen_width(user32) -> int:
    """The width of the screen, or a width that fits most screens."""

    try:
        width = int(user32.GetSystemMetrics(SM_CXSCREEN))
        if width > 0:
            return width
    except Exception:  # noqa: BLE001 - a stand-in may not know the screen
        pass
    return 1920


def _ensure_class(user32, gdi32, kernel32) -> int:
    """Register the class of the overlay once, and keep the callback alive.

    The callback is the address that Windows calls, so it has to live as
    long as the program does.
    """

    global _CLASS_ATOM, _CALLBACK, _INSTANCE
    if _CLASS_ATOM:
        return _CLASS_ATOM
    def procedure(hwnd, message, wparam, lparam):
        if message == WM_PAINT:
            overlay = _overlay_at(hwnd)
            if overlay is not None:
                overlay._repaint()
                try:
                    user32.ValidateRect(hwnd, None)
                except Exception:  # noqa: BLE001 - the paint is a bonus
                    pass
                return 0
        return user32.DefWindowProcW(hwnd, message, wparam, lparam)

    callback = ctypes.WINFUNCTYPE(
        ctypes.c_long, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
    )(procedure)

    window_class = _WindowClass()
    window_class.style = 0x0008 | 0x0002
    window_class.wnd_proc = callback
    _INSTANCE = kernel32.GetModuleHandleW(None)
    window_class.instance = _INSTANCE
    window_class.background = gdi32.CreateSolidBrush(wintypes.COLORREF(BACKGROUND_COLOUR))
    window_class.class_name = CLASS_NAME
    atom = user32.RegisterClassW(ctypes.byref(window_class))
    _CLASS_ATOM = int(atom or 0)
    _CALLBACKS.append(callback)
    _CALLBACK = callback
    return _CLASS_ATOM


def _draw_texts(user32, gdi32, hdc, value: str, instruction: str) -> None:
    """Write the seconds and the instruction with the GDI of Windows.

    The drawing is best effort: a stand-in of the tests may not have the
    functions of the text, and a number that is not drawn does not stop
    the wait.  When the text cannot be drawn, a plain circle marks the
    place of the number instead.
    """

    font = None
    try:
        font = gdi32.GetStockObject(DEFAULT_GUI_FONT)
    except Exception:  # noqa: BLE001 - the stock font is a bonus
        font = None
    old = None
    if font:
        try:
            old = gdi32.SelectObject(hdc, font)
        except Exception:  # noqa: BLE001 - the stock font is a bonus
            old = None
    try:
        gdi32.SetBkMode(hdc, OPAQUE)
        gdi32.SetTextColor(hdc, wintypes.COLORREF(TEXT_COLOUR))
        gdi32.SetBkColor(hdc, wintypes.COLORREF(BACKGROUND_COLOUR))
        drawn = False
        try:
            gdi32.TextOutW(hdc, 160, 24, value, len(value))
            gdi32.TextOutW(hdc, 24, 126, instruction, len(instruction))
            drawn = True
        except Exception:  # noqa: BLE001 - the text is a bonus
            drawn = False
        if not drawn:
            # Without the text, a circle still tells that the wait goes
            # on, and its place is where the number would be.
            gdi32.Ellipse(hdc, 160, 30, 220, 110)
    finally:
        if font and old:
            try:
                gdi32.SelectObject(hdc, old)
            except Exception:  # noqa: BLE001 - the stock font is a bonus
                pass


class Overlay:
    """The countdown that stays above the windows while a click is waited for.

    The window is made and destroyed by the thread of the overlay, so
    the caller only starts it, reads :meth:`remaining` and closes it.
    """

    def __init__(
        self,
        seconds: int,
        user32=None,
        gdi32=None,
        kernel32=None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        instruction: str = INSTRUCTION,
    ) -> None:
        self._user32 = user32
        self._gdi32 = gdi32
        self._kernel32 = kernel32
        self._clock = clock
        self._sleep = sleep
        # The words on the window are in the language of the user, so
        # the caller gives them.
        self._instruction = str(instruction or INSTRUCTION)
        self._remaining = max(0, int(seconds))
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._hwnd = None
        self._thread: threading.Thread | None = None

    def remaining(self) -> int:
        """The seconds that are left, and zero when the wait is over."""

        with self._lock:
            return int(self._remaining)

    def wait_ready(self, timeout: float = 2.0) -> bool:
        """Wait until the window is made, or the time runs out."""

        return self._ready.wait(timeout=timeout)

    def join(self, timeout: float | None = None) -> None:
        """Wait until the thread of the overlay is done."""

        if self._thread is not None:
            self._thread.join(timeout=timeout)

    def close(self) -> None:
        """Put the overlay away, from any thread, more than once.

        A window is destroyed by the thread that made it, so the close
        only asks: the flag ends the loop of the pump, and the message
        wakes the pump up if it is waiting in the system.
        """

        self._stop.set()
        hwnd = self._hwnd
        if hwnd:
            try:
                self._user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            except Exception:  # noqa: BLE001 - the flag ends the loop anyway
                pass

    # -- the thread of the window --------------------------------------
    def start(self) -> None:
        self._thread = threading.Thread(
            target=self._run, name="mivibe-capture-overlay", daemon=True
        )
        self._thread.start()

    def _run(self) -> None:
        self._create_window()
        self._ready.set()
        if self._hwnd:
            self._repaint()
        tick = self._clock() + 1.0
        while not self._stop.is_set() and self.remaining() > 0:
            self._pump_messages()
            now = self._clock()
            if now >= tick:
                with self._lock:
                    if self._remaining > 0:
                        self._remaining -= 1
                self._repaint()
                tick = tick + 1.0
            self._sleep(PUMP_INTERVAL_S)
        self._teardown()

    def _create_window(self) -> None:
        try:
            _prepare(self._user32, self._gdi32, self._kernel32)
            _ensure_class(self._user32, self._gdi32, self._kernel32)
            x = max(0, (_screen_width(self._user32) - WIDTH) // 2)
            hwnd = self._user32.CreateWindowExW(
                WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT,
                CLASS_NAME,
                "",
                WS_POPUP,
                x,
                TOP_MARGIN,
                WIDTH,
                HEIGHT,
                None,
                None,
                _INSTANCE,
                None,
            )
        except Exception:  # noqa: BLE001 - the wait goes on without the window
            hwnd = None
        self._hwnd = int(hwnd) if hwnd else None
        if not self._hwnd:
            return
        with _ACTIVE_LOCK:
            _ACTIVE[self._hwnd] = self
        try:
            self._user32.ShowWindow(self._hwnd, SW_SHOW)
            self._user32.SetWindowPos(
                self._hwnd,
                HWND_TOPMOST,
                0,
                0,
                0,
                0,
                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
            )
        except Exception:  # noqa: BLE001 - the window is shown enough
            pass

    def _pump_messages(self) -> None:
        message = wintypes.MSG()
        try:
            while self._user32.PeekMessageW(ctypes.byref(message), None, 0, 0, PM_REMOVE):
                self._user32.TranslateMessage(ctypes.byref(message))
                self._user32.DispatchMessageW(ctypes.byref(message))
        except Exception:  # noqa: BLE001 - a stand-in may have no messages
            pass

    def _repaint(self) -> None:
        hwnd = self._hwnd
        if not hwnd:
            return
        try:
            hdc = self._user32.GetDC(hwnd)
        except Exception:  # noqa: BLE001 - the paint is a bonus
            return
        if not hdc:
            return
        try:
            with self._lock:
                value = str(self._remaining)
            _draw_texts(self._user32, self._gdi32, hdc, value, self._instruction)
        except Exception:  # noqa: BLE001 - the paint is a bonus
            pass
        finally:
            try:
                self._user32.ReleaseDC(hwnd, hdc)
            except Exception:  # noqa: BLE001 - the paint is a bonus
                pass
        try:
            self._user32.ValidateRect(hwnd, None)
        except Exception:  # noqa: BLE001 - the paint is a bonus
            pass

    def _teardown(self) -> None:
        hwnd = self._hwnd
        if hwnd:
            with _ACTIVE_LOCK:
                _ACTIVE.pop(int(hwnd), None)
            try:
                self._user32.DestroyWindow(hwnd)
            except Exception:  # noqa: BLE001 - the window may be gone already
                pass
        self._hwnd = None


def show_overlay(
    seconds: int,
    user32=None,
    gdi32=None,
    kernel32=None,
    *,
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
    instruction: str = INSTRUCTION,
) -> Overlay:
    """Show the countdown for that many seconds.

    The overlay lives on a thread of its own, so this answers at once
    and the caller reads :meth:`Overlay.remaining` or closes it with
    :meth:`Overlay.close` from any thread.  When there is no Windows,
    the countdown still runs, only nothing is shown.
    """

    if user32 is None:
        if not hasattr(ctypes, "windll"):
            user32 = gdi32 = kernel32 = None
        else:
            user32 = ctypes.windll.user32
            gdi32 = ctypes.windll.gdi32
            kernel32 = ctypes.windll.kernel32
    overlay = Overlay(
        int(seconds),
        user32,
        gdi32,
        kernel32,
        clock=clock,
        sleep=sleep,
        instruction=instruction,
    )
    overlay.start()
    return overlay
