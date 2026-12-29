"""The icon of the desktop shortcut (POC_027A).

The shortcut of the desktop shows the icon file that lies next to the
program, so the picture that the user picked is shown there as well.

Windows keeps the picture of a shortcut until the computer is started
again, so the shell has to be told that the icon file has changed.
"""

from __future__ import annotations

from pathlib import Path
import sys


# The name of the icon file that lies next to the program.
ICON_NAME = "MiVibeRemote.ico"

# SHCNE_ASSOCCHANGED, SHCNF_IDLIST.  The shell reads the icon file
# again when it is told that the programs have changed.
SHCNE_ASSOCCHANGED = 0x08000000
SHCNF_IDLIST = 0x0000
SHCNF_FLUSH = 0x1000


def icon_file_of_the_program(program: Path | None) -> Path | None:
    """The icon file that lies next to the program.

    The shortcut of the desktop points at the program, and Windows takes
    the picture of the icon file that is beside it.  So there is one
    file, and the picture that the user picked is written into it.
    """

    if program is None:
        return None
    return Path(program).resolve().parent / ICON_NAME


def write_the_icon(
    target: Path,
    settings: Path | None = None,
    notify=None,
) -> Path:
    """Write the icon file of the shortcut and tell the shell about it.

    The file carries the picture that the user picked, so the shortcut
    of the desktop shows it after the shell has read the file again.
    """

    from standalone import app_icon

    path = app_icon.write_the_desktop_icon(target, settings=settings)
    if notify is None:
        notify = _tell_the_shell
    try:
        notify(path)
    except Exception as exc:  # noqa: BLE001 - the shell is a bonus
        print(
            f"DESKTOP ICON the shell was not told: {type(exc).__name__}: {exc}",
            file=sys.stderr,
            flush=True,
        )
    return path


def _tell_the_shell(path: Path) -> None:
    """Ask the shell to read the icon file again.

    Without this the shortcut of the desktop keeps the old picture until
    the computer is started again.
    """

    import ctypes

    if not hasattr(ctypes, "windll"):
        return
    shell32 = ctypes.windll.shell32
    shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST | SHCNF_FLUSH, None, None)


def refresh_the_desktop_icon(settings: Path | None = None) -> Path | None:
    """Write the icon of the shortcut of the program that is running.

    The picture of the user is written into the file beside the program,
    so the shortcut of the desktop shows it.  There is no such file when
    the program runs from the source, so nothing is written then.
    """

    from standalone import app_icon

    target = app_icon.shortcut_icon_path()
    if target is None:
        return None
    try:
        return write_the_icon(target, settings=settings)
    except OSError as exc:
        print(
            f"DESKTOP ICON the icon was not written: {type(exc).__name__}: {exc}",
            file=sys.stderr,
            flush=True,
        )
        return None
