"""Make the process aware of the scale of the screen (POC_027A).

A process that does not know the scale reads the position of the pointer
and the place of a window in a scaled up space.  The screen click action
needs the real position, so the process has to be aware of the scale.

The call is made before the window of the web view is made, because the
web view reads the scale of the screen as well.
"""

from __future__ import annotations

import ctypes


# The awareness of the process, from the least to the most exact one.
DPI_AWARENESS_INVALID = -1
DPI_AWARENESS_UNAWARE = 0
DPI_AWARENESS_SYSTEM = 1
DPI_AWARENESS_PER_MONITOR = 2
DPI_AWARENESS_PER_MONITOR_V2 = 3


def set_dpi_awareness() -> str:
    """Make the process aware of the scale of the screen.

    The way that Windows offers is tried from the newest to the oldest
    one, because the old ones are gone on new Windows.  The name of the
    way that worked is returned, so it can be written in the log.
    """

    if not hasattr(ctypes, "windll"):
        return "not windows"

    user32 = ctypes.windll.user32
    try:
        # The newest one: every monitor has its own scale.
        user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        user32.SetProcessDpiAwarenessContext.restype = ctypes.c_bool
        context = ctypes.c_void_p(-4)  # DPI_AWARENESS_CONTEXT_PER_MONITOR_AWARE_V2
        if user32.SetProcessDpiAwarenessContext(context):
            return "per monitor v2"
    except (AttributeError, OSError):
        pass

    try:
        # The one before it: every monitor has its own scale, with the
        # handling of the mixed modes.
        shcore = ctypes.WinDLL("shcore")
        shcore.SetProcessDpiAwareness.argtypes = [ctypes.c_int]
        shcore.SetProcessDpiAwareness.restype = ctypes.c_long
        if shcore.SetProcessDpiAwareness(DPI_AWARENESS_PER_MONITOR) == 0:
            return "per monitor"
    except (AttributeError, OSError):
        pass

    try:
        # The old one: the scale of the main screen for the whole process.
        if user32.SetProcessDPIAware():
            return "system"
    except (AttributeError, OSError):
        pass

    return "unaware"
