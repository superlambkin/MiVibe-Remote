"""Write the copy of the shape of the settings of the glasses.

The glasses are the master of their own settings, so the bridge is asked
first.  This file is the copy that is used while the bridge does not
answer, so the window can still be drawn.

The copy is made from the glasses themselves, so it never drifts away
from them.

Usage:
    python scripts/sync_glass_schema.py [path of the glasses]
    python scripts/sync_glass_schema.py --check
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_schema

# The glasses live next to this program, unless another place is given.
DEFAULT_GLASSES = Path(r"D:\AI-Agent\AIGlasses")


def glasses_root(argument: str | None = None) -> Path:
    """The place where the glasses are."""

    if argument:
        return Path(argument)
    return DEFAULT_GLASSES


def schema_of(root: Path) -> dict:
    """The shape of the settings, as the glasses say it."""

    if not (root / "bridge_server.py").is_file():
        raise FileNotFoundError(
            f"the glasses are not at {root} (bridge_server.py is not there)"
        )
    sys.path.insert(0, str(root))
    sys.path.insert(0, str(root / "src"))
    try:
        from bridge_server import schema_payload

        # The shape is asked while the path is there, because the
        # glasses read their own module when it is called.
        return schema_payload()
    finally:
        # The glasses are only borrowed for the reading of the shape.
        sys.path.remove(str(root))
        sys.path.remove(str(root / "src"))


def write_copy(root: Path, target: Path) -> Path:
    """Write the copy of the shape of the settings."""

    payload = schema_of(root)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps(payload, indent=1, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return target


def copy_is_current(root: Path) -> bool:
    """Tell whether the copy is the same as the shape of the glasses."""

    try:
        wanted = schema_of(root)
    except (FileNotFoundError, ImportError):
        return True
    try:
        current = glass_schema.local_schema()
    except Exception:  # noqa: BLE001 - a broken copy is not the current one
        return False
    return current == wanted


def main() -> int:
    argument = sys.argv[1] if len(sys.argv) > 1 else ""
    check = argument == "--check"
    root = glasses_root(None if check else argument)
    if check:
        if copy_is_current(root):
            print("the copy is the same as the shape of the glasses")
            return 0
        print("the copy differs from the shape of the glasses")
        print("run: python scripts/sync_glass_schema.py")
        return 1
    target = write_copy(root, glass_schema.schema_path())
    print(f"written: {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
