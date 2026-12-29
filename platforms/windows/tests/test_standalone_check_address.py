"""The check scripts find the application that is running (POC_027A).

The application writes the address of its window to a file, because the
port changes when the preferred one is taken.  The check scripts read
that file, so they reach the window in every case.
"""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from app_address import DEFAULT_PORT, address_file, base_url


class AddressTests(unittest.TestCase):
    """The address of the running window is found."""

    def test_the_address_that_was_written_is_used(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "ui_url.txt").write_text(
                "http://127.0.0.1:47322/", encoding="utf-8"
            )

            found = base_url(root)

        self.assertEqual(found, "http://127.0.0.1:47322")

    def test_the_preferred_address_is_used_when_nothing_was_written(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            found = base_url(Path(temporary))

        self.assertEqual(found, f"http://127.0.0.1:{DEFAULT_PORT}")

    def test_an_address_without_the_scheme_is_still_understood(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "ui_url.txt").write_text(
                "127.0.0.1:47323", encoding="utf-8"
            )

            found = base_url(root)

        self.assertEqual(found, "http://127.0.0.1:47323")

    def test_a_broken_file_does_not_stop_the_check(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "ui_url.txt").write_bytes(b"\xff\xfe\x00broken")

            found = base_url(root)

        self.assertEqual(found, f"http://127.0.0.1:{DEFAULT_PORT}")

    def test_the_file_is_looked_for_in_the_application_folder(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)

            found = address_file(root)

        self.assertEqual(found.name, "ui_url.txt")
        self.assertEqual(found.parent, root)


if __name__ == "__main__":
    unittest.main()
