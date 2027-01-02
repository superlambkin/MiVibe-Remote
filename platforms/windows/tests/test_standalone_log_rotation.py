"""The log of the program must not grow for ever.

The program writes a line every few seconds, so the log would grow to
many megabytes in a few days.  The newest part is kept, because that is
what tells what happened.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

import standalone.web_main as web_main


class LogRotationTests(unittest.TestCase):
    """The log of the program is made small when it grows."""

    def test_the_log_is_made_small_and_the_newest_part_is_kept(self) -> None:
        import tempfile

        from standalone.log_rotation import trim_the_log

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "host.log"
            path.write_bytes(b"old" * 1000 + b"new" * 100)

            trim_the_log(path, max_bytes=1000, keep_bytes=300)

            self.assertEqual(path.stat().st_size, 300)
            self.assertTrue(path.read_bytes().endswith(b"new" * 100))

    def test_the_program_makes_its_log_small(self) -> None:
        import tempfile

        with tempfile.TemporaryDirectory() as folder:
            log_dir = Path(folder)
            with mock.patch.object(web_main, "LOG_DIR", log_dir):
                with mock.patch(
                    "standalone.log_rotation.MAX_BYTES", 4096
                ):
                    with mock.patch(
                        "standalone.log_rotation.KEEP_BYTES", 512
                    ):
                        for _ in range(200):
                            web_main._log("a line of the log of the program")
                        size = (log_dir / "host.log").stat().st_size

            # The log is small, and the newest line is still in it.
            self.assertLessEqual(size, 4096 + 4096)
            self.assertIn("a line of the log of the program", (log_dir / "host.log").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
