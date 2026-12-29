"""The address of the running application (POC_027A).

The check scripts drive the application that is running, so they have to
know its address.  The application writes the address it uses to a file,
because the port changes when the preferred one is taken.
"""

from __future__ import annotations

from pathlib import Path
import os


# The port the application prefers.
DEFAULT_PORT = 47321

# The name of the file that holds the address of the window.
ADDRESS_FILE = "ui_url.txt"


def address_file(appdata: Path | None = None) -> Path:
    """The file that holds the address of the running application."""

    if appdata is None:
        root = Path(os.environ.get("APPDATA", str(Path.home())))
        appdata = root / "MiVibeRemote"
    return Path(appdata) / ADDRESS_FILE


def base_url(appdata: Path | None = None) -> str:
    """The address of the running application.

    The address that the application wrote is used, so the check reaches
    the window even when the port is not the preferred one.  The preferred
    address is the answer when nothing was written yet.
    """

    try:
        written = address_file(appdata).read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        written = ""
    if not written:
        return f"http://127.0.0.1:{DEFAULT_PORT}"
    if not written.startswith(("http://", "https://")):
        written = f"http://{written}"
    return written.rstrip("/")
