# The shape of the settings of the glasses, as a local copy.
#
# The glasses are the master of their own settings, so the bridge is
# asked first.  This file is the copy that is used while the bridge does
# not answer, so the window can still be drawn.

import json
from pathlib import Path


EMPTY: dict = {"groups": [], "fields": {}}


def schema_path() -> Path:
    """The file with the copy, next to this module.

    A packaged application keeps the file in the folder of the program,
    because the module itself is inside the program.
    """

    import sys

    if getattr(sys, "frozen", False):
        base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
        return base / "standalone" / "glass_schema.json"
    return Path(__file__).resolve().parent / "glass_schema.json"


def local_schema() -> dict:
    """The copy of the shape of the settings."""

    try:
        loaded = json.loads(schema_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(EMPTY)
    if not isinstance(loaded, dict):
        return dict(EMPTY)
    return loaded
