"""Start MiVibe Remote when Windows starts (POC_027A).

The setting is stored in the per user Run key, so no administrator rights
and no scheduled task are needed.
"""

from __future__ import annotations

import sys
import winreg
from typing import Callable, Mapping


RUN_KEY_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
DEFAULT_VALUE_NAME = "MiVibeRemote"


def build_run_value(executable: str, arguments: list[str] | None = None) -> str:
    """Build the Run value for an executable and its arguments."""

    parts = [f'"{executable}"']
    for argument in arguments or []:
        text = str(argument)
        needs_quotes = " " in text or "\\" in text
        parts.append(f'"{text}"' if needs_quotes else text)
    return " ".join(parts)


def parse_run_value(value: str) -> tuple[str, list[str]]:
    """Split a Run value into the executable path and its arguments."""

    text = str(value or "").strip()
    if not text:
        raise ValueError("自動起動のコマンドが空です")

    if text.startswith('"'):
        end = text.find('"', 1)
        if end < 0:
            raise ValueError("自動起動のコマンドが壊れています")
        path = text[1:end]
        rest = text[end + 1 :].strip()
    else:
        head, _, rest = text.partition(" ")
        path = head
        rest = rest.strip()

    arguments: list[str] = []
    index = 0
    length = len(rest)
    while index < length:
        while index < length and rest[index].isspace():
            index += 1
        if index >= length:
            break
        if rest[index] == '"':
            end = rest.find('"', index + 1)
            if end < 0:
                raise ValueError("自動起動のコマンドが壊れています")
            arguments.append(rest[index + 1 : end])
            index = end + 1
        else:
            start = index
            while index < length and not rest[index].isspace():
                index += 1
            arguments.append(rest[start:index])
    return path, arguments


def autostart_command(executable: str, arguments: list[str] | None = None) -> str:
    """Return the full command line used for the autostart entry."""

    return build_run_value(executable, arguments)


def read_run_values(value_name: str = DEFAULT_VALUE_NAME) -> dict[str, str]:
    """Return the Run key values as a plain dictionary."""

    values: dict[str, str] = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY_PATH) as key:
            index = 0
            while True:
                try:
                    name, value, _kind = winreg.EnumValue(key, index)
                except OSError:
                    break
                index += 1
                values[str(name)] = str(value)
    except OSError:
        return {}
    return values


def write_run_value(name: str, value: str) -> None:
    """Write one Run key value."""

    with winreg.CreateKeyEx(
        winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE
    ) as key:
        winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def remove_run_value(name: str) -> None:
    """Remove one Run key value, ignoring a missing entry."""

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, RUN_KEY_PATH, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        return


def autostart_enabled(
    values: Mapping[str, str],
    value_name: str = DEFAULT_VALUE_NAME,
    expected: str | None = None,
) -> bool:
    """Report whether the autostart entry exists (and matches)."""

    current = values.get(value_name)
    if not current:
        return False
    if expected is None:
        return True
    return current.strip() == expected.strip()


def set_autostart(
    enabled: bool,
    executable: str,
    arguments: list[str] | None = None,
    value_name: str = DEFAULT_VALUE_NAME,
    write_value: Callable[[str, str], None] = write_run_value,
    remove_value: Callable[[str], None] = remove_run_value,
) -> str:
    """Enable or disable the autostart entry and return the stored command."""

    if not enabled:
        remove_value(value_name)
        return ""
    command = autostart_command(executable, arguments)
    write_value(value_name, command)
    return command


def current_autostart_command(value_name: str = DEFAULT_VALUE_NAME) -> str:
    """Return the stored autostart command, or an empty string."""

    return read_run_values(value_name).get(value_name, "")


def pythonw_autostart_command() -> str:
    """Build the autostart command for the current packaged or source run."""

    import os

    # Packaged executable runs directly without a Python entry script.
    if getattr(sys, "frozen", False):
        return autostart_command(sys.executable, ["--minimized"])

    # This file lives in <windows>/source/standalone, so the windows folder
    # is three levels up.  The virtual environment lives there as well.
    windows_root = os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    )
    pythonw = os.path.join(windows_root, ".venv", "Scripts", "pythonw.exe")
    entry = os.path.join(windows_root, "source", "standalone", "web_main.py")
    if os.path.isfile(pythonw):
        return autostart_command(pythonw, [entry, "--minimized"])
    return autostart_command(sys.executable, [entry, "--minimized"])
