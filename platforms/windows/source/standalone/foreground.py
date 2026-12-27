"""Follow the application in the foreground (POC_027A).

The remote can carry a different mapping per application.  Windows reports
the foreground window, and the process name decides which profile belongs
to it.
"""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


@dataclass(frozen=True)
class ForegroundApp:
    """The application that currently owns the focus."""

    process: str
    title: str
    executable: str

    @property
    def name(self) -> str:
        """The file name without the directory, for example Obsidian.exe."""

        return Path(self.process).name or self.process


def normalize_process(name: str) -> str:
    """Return the comparable form of a process name."""

    return Path(str(name or "").strip()).name.casefold()


def profile_for_process(
    process_name: str,
    process_map: Mapping[str, str],
) -> str | None:
    """Return the profile that belongs to a process, if one is mapped."""

    if not process_name:
        return None
    target = normalize_process(process_name)
    for pattern, profile in (process_map or {}).items():
        if not profile:
            continue
        if normalize_process(pattern) == target:
            return str(profile)
    return None


def detect_foreground() -> ForegroundApp | None:
    """Return the foreground application, or None when it cannot be read."""

    if not hasattr(ctypes, "windll"):
        return None
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        handle = user32.GetForegroundWindow()
        if not handle:
            return None

        process_id = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(handle, ctypes.byref(process_id))

        buffer = ctypes.create_unicode_buffer(1024)
        user32.GetWindowTextW(handle, buffer, 1024)
        title = buffer.value

        executable = ""
        process_handle = kernel32.OpenProcess(0x1000, False, process_id.value)
        if process_handle:
            try:
                size = ctypes.c_ulong(len(buffer))
                if kernel32.QueryFullProcessImageNameW(
                    process_handle, 0, buffer, ctypes.byref(size)
                ):
                    executable = buffer.value
            finally:
                kernel32.CloseHandle(process_handle)

        return ForegroundApp(
            process=Path(executable).name if executable else "",
            title=title,
            executable=executable,
        )
    except Exception:  # noqa: BLE001 - the check must never break the app
        return None
