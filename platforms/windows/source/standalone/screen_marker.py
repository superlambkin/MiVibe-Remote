"""Show a point on the screen (POC_027A).

A mapping that was recorded with a click on the screen carries the
position of that click.  Showing a circle there shows where the click
would land, without moving the pointer of the user.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import time


WS_POPUP = 0x80000000
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOPMOST = 0x00000008
SW_SHOW = 5
ULW_ALPHA = 0x02
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
BI_RGB = 0
DIB_RGB_COLORS = 0
HWND_TOPMOST = -1


class _BitmapInfoHeader(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", ctypes.c_long),
        ("biHeight", ctypes.c_long),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _BitmapInfo(ctypes.Structure):
    _fields_ = [("bmiHeader", _BitmapInfoHeader), ("bmiColors", wintypes.DWORD * 3)]


class _Point(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _Size(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_long), ("cy", ctypes.c_long)]


class _BlendFunction(ctypes.Structure):
    _fields_ = [
        ("BlendOp", wintypes.BYTE),
        ("BlendFlags", wintypes.BYTE),
        ("SourceConstantAlpha", wintypes.BYTE),
        ("AlphaFormat", wintypes.BYTE),
    ]


def show_marker(x: int, y: int, size: int = 52, milliseconds: int = 1600) -> bool:
    """Show a circle on the screen at the point.

    The circle is a window on its own, so it stays above everything and
    does not take the focus away from the window of the user.
    """

    if not hasattr(ctypes, "windll"):
        return False
    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32

    side = max(16, int(size))
    header = _BitmapInfoHeader()
    header.biSize = ctypes.sizeof(_BitmapInfoHeader)
    header.biWidth = side
    header.biHeight = -side
    header.biPlanes = 1
    header.biBitCount = 32
    header.biCompression = BI_RGB
    info = _BitmapInfo()
    info.bmiHeader = header

    screen = user32.GetDC(None)
    if not screen:
        return False
    memory = ctypes.create_string_buffer(side * side * 4)
    bitmap = gdi32.CreateDIBSection(
        screen, ctypes.byref(info), DIB_RGB_COLORS, ctypes.byref(memory), None, 0
    )
    if not bitmap:
        user32.ReleaseDC(None, screen)
        return False

    # The circle is written into the picture of the window.
    centre = (side - 1) / 2.0
    radius = side / 2.0 - 1.0
    for row in range(side):
        for column in range(side):
            distance = ((column - centre) ** 2 + (row - centre) ** 2) ** 0.5
            offset = (row * side + column) * 4
            if distance <= radius - 2.0:
                alpha = 235
                red, green, blue = 244, 96, 92
            elif distance <= radius:
                alpha = int(235 * (radius - distance) / 2.0)
                red, green, blue = 244, 96, 92
            else:
                alpha = 0
                red = green = blue = 0
            memory[offset] = blue
            memory[offset + 1] = green
            memory[offset + 2] = red
            memory[offset + 3] = alpha

    window = user32.CreateWindowExW(
        WS_EX_LAYERED
        | WS_EX_TRANSPARENT
        | WS_EX_TOOLWINDOW
        | WS_EX_NOACTIVATE
        | WS_EX_TOPMOST,
        "STATIC",
        "",
        WS_POPUP,
        int(x) - side // 2,
        int(y) - side // 2,
        side,
        side,
        None,
        None,
        None,
        None,
    )
    if not window:
        gdi32.DeleteObject(bitmap)
        user32.ReleaseDC(None, screen)
        return False

    device = gdi32.CreateCompatibleDC(screen)
    old = gdi32.SelectObject(device, bitmap)
    position = _Point(0, 0)
    destination = _Point(int(x) - side // 2, int(y) - side // 2)
    extent = _Size(side, side)
    blend = _BlendFunction()
    blend.BlendOp = AC_SRC_OVER
    blend.SourceConstantAlpha = 255
    blend.AlphaFormat = AC_SRC_ALPHA
    user32.UpdateLayeredWindow(
        window,
        screen,
        ctypes.byref(destination),
        ctypes.byref(extent),
        device,
        ctypes.byref(position),
        0,
        ctypes.byref(blend),
        ULW_ALPHA,
    )
    user32.ShowWindow(window, SW_SHOW)
    user32.SetWindowPos(window, HWND_TOPMOST, 0, 0, 0, 0, 0x0001 | 0x0002)

    time.sleep(max(0.2, float(milliseconds) / 1000.0))

    user32.DestroyWindow(window)
    gdi32.SelectObject(device, old)
    gdi32.DeleteObject(bitmap)
    gdi32.DeleteDC(device)
    user32.ReleaseDC(None, screen)
    return True
