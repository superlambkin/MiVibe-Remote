"""The copy of the shape of the settings of the glasses.

The glasses are the master of their own settings, so their shape is
asked from them.  This copy is the one that is used while the bridge
does not answer, so it has to be the same as theirs.

The test is skipped when the glasses are not on this machine.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_schema

GLASSES = Path(r"D:\AI-Agent\AIGlasses")


def _shape_of_the_glasses() -> dict | None:
    """The shape of the settings, as the glasses say it."""

    if not (GLASSES / "bridge_server.py").is_file():
        return None
    sys.path.insert(0, str(GLASSES))
    sys.path.insert(0, str(GLASSES / "src"))
    try:
        from bridge_server import schema_payload

        # The shape is asked while the path is there, because the
        # glasses read their own module when it is called.
        return schema_payload()
    except ImportError:
        return None
    finally:
        sys.path.remove(str(GLASSES))
        sys.path.remove(str(GLASSES / "src"))


class GlassSchemaCopyTests(unittest.TestCase):
    """The copy of the shape is the same as the shape of the glasses."""

    def test_the_copy_is_the_same_as_the_glasses(self) -> None:
        wanted = _shape_of_the_glasses()
        if wanted is None:
            self.skipTest("the glasses are not on this machine")

        current = glass_schema.local_schema()
        self.assertEqual(
            sorted(current.get("fields", {})),
            sorted(wanted.get("fields", {})),
        )
        for group, fields in wanted.get("fields", {}).items():
            mine = {
                (field["key"], field["kind"], bool(field.get("readonly")))
                for field in current.get("fields", {}).get(group, [])
            }
            theirs = {
                (field["key"], field["kind"], bool(field.get("readonly")))
                for field in fields
            }
            self.assertEqual(mine, theirs, group)


class GlassSchemaFileTests(unittest.TestCase):
    """The copy is a file that can be read."""

    def test_the_copy_is_there(self) -> None:
        self.assertTrue(glass_schema.schema_path().is_file())

    def test_the_copy_holds_the_shape(self) -> None:
        loaded = json.loads(
            glass_schema.schema_path().read_text(encoding="utf-8")
        )
        self.assertIn("fields", loaded)
        self.assertIn("groups", loaded)


if __name__ == "__main__":
    unittest.main()
