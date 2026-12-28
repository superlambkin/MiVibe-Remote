from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.dpi_awareness import set_dpi_awareness


class DpiAwarenessTests(unittest.TestCase):
    def test_the_process_knows_the_scale_of_the_screen(self) -> None:
        # A process that does not know the scale reads the position of the
        # pointer in a scaled up space, so the click would not land where
        # the user pointed.
        result = set_dpi_awareness()

        self.assertIn(result, ("per monitor v2", "per monitor", "system"))

    def test_the_scale_is_set_before_the_window_is_made(self) -> None:
        # The scale has to be known before any window is made.
        source = Path(SOURCE / "standalone" / "web_main.py").read_text(encoding="utf-8")

        self.assertIn("set_dpi_awareness", source)
        # The setting is made in the entry point, before the application is
        # run and the window is made.
        main_start = source.index("def main(")
        main_body = source[main_start:]
        self.assertLess(
            main_body.index("set_dpi_awareness()"),
            main_body.index("app.run()"),
        )

    def test_the_workers_are_left_alone(self) -> None:
        # Only the window of the application needs the scale.  A worker
        # that would set it as well would not get it, because the setting
        # can be made only once in a process.
        source = Path(SOURCE / "standalone" / "web_main.py").read_text(encoding="utf-8")

        role_branch = source.index('arguments[:1] == ["--role"]')
        awareness_call = source.index("set_dpi_awareness()")
        self.assertGreater(awareness_call, role_branch)


class RustTapDpiTests(unittest.TestCase):
    def test_the_tap_knows_the_scale_of_the_screen(self) -> None:
        # The tap is the one that clicks, so it has to know the scale.
        source = (
            Path(SOURCE).parent / "rust" / "hid_tap" / "src" / "input.rs"
        ).read_text(encoding="utf-8")

        self.assertIn("SetProcessDpiAwarenessContext", source)
        self.assertIn("set_dpi_awareness", source)


if __name__ == "__main__":
    unittest.main()
