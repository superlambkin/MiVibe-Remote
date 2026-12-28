"""Show a point on the screen (POC_027A).

A mapping that was recorded with a click on the screen carries the
position of that click.  Showing a circle there shows where the click
would land, without moving the pointer of the user.

The circle is a small window on its own, cut into a circle.  It stays
above the other windows and never takes the focus away from the window
of the user.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import time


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
WM_DESTROY = 0x0002

CLASS_NAME = "MiVibeRemoteMarker"
BRUSH = 0x005C60F4  # the colour of the circle (COLORREF is BGR: 244, 96, 92)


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


def _prepare(user32, gdi32, kernel32):
    """Tell the system how the handles and the messages look."""

    user32.CreateWindowExW.argtypes = [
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
    ]
    user32.CreateWindowExW.restype = wintypes.HWND
    user32.RegisterClassW.argtypes = [ctypes.POINTER(_WindowClass)]
    user32.RegisterClassW.restype = wintypes.ATOM
    user32.DefWindowProcW.argtypes = [
        wintypes.HWND,
        wintypes.UINT,
        wintypes.WPARAM,
        wintypes.LPARAM,
    ]
    user32.DefWindowProcW.restype = ctypes.c_long
    user32.SetWindowRgn.argtypes = [wintypes.HWND, wintypes.HANDLE, wintypes.BOOL]
    user32.SetWindowRgn.restype = ctypes.c_int
    user32.PeekMessageW.argtypes = [
        ctypes.POINTER(wintypes.MSG),
        wintypes.HWND,
        wintypes.UINT,
        wintypes.UINT,
        wintypes.UINT,
    ]
    user32.PeekMessageW.restype = wintypes.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    gdi32.CreateSolidBrush.restype = wintypes.HBRUSH
    gdi32.CreateEllipticRgn.restype = wintypes.HANDLE


def show_marker(x: int, y: int, size: int = 60, milliseconds: int = 2200) -> bool:
    """Show a circle on the screen at the point.

    The circle is a window on its own, so it stays above everything and
    does not take the focus away from the window of the user.
    """

    if not hasattr(ctypes, "windll"):
        return False
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    kernel32 = ctypes.windll.kernel32
    _prepare(user32, gdi32, kernel32)

    def procedure(hwnd, message, wparam, lparam):
        return user32.DefWindowProcW(hwnd, message, wparam, lparam)

    callback = ctypes.WINFUNCTYPE(
        ctypes.c_long, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM
    )(procedure)

    side = max(24, int(size))
    window_class = _WindowClass()
    window_class.style = 0x0008 | 0x0002
    window_class.wnd_proc = callback
    window_class.instance = kernel32.GetModuleHandleW(None)
    window_class.background = gdi32.CreateSolidBrush(wintypes.COLORREF(BRUSH))
    window_class.class_name = CLASS_NAME
    user32.RegisterClassW(ctypes.byref(window_class))

    window = user32.CreateWindowExW(
        WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE | WS_EX_TRANSPARENT,
        CLASS_NAME,
        "",
        WS_POPUP,
        int(x) - side // 2,
        int(y) - side // 2,
        side,
        side,
        None,
        None,
        window_class.instance,
        None,
    )
    if not window:
        return False

    # The window is cut into a circle.
    region = gdi32.CreateEllipticRgn(0, 0, side, side)
    if region:
        user32.SetWindowRgn(window, region, True)

    user32.ShowWindow(window, SW_SHOW)
    user32.SetWindowPos(
        window,
        HWND_TOPMOST,
        0,
        0,
        0,
        0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW,
    )

    # The window needs messages, so that it can paint itself.
    message = wintypes.MSG()
    deadline = time.monotonic() + max(0.2, float(milliseconds) / 1000.0)
    while time.monotonic() < deadline:
        while user32.PeekMessageW(ctypes.byref(message), None, 0, 0, PM_REMOVE):
            user32.TranslateMessage(ctypes.byref(message))
            user32.DispatchMessageW(ctypes.byref(message))
        time.sleep(0.01)

    user32.DestroyWindow(window)
    return True
