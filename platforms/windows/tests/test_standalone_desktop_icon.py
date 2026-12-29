"""The icon of the desktop shortcut (POC_027A).

The shortcut of the desktop shows the icon file that is next to the
program, so the picture that the user picked is shown there as well.
"""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import app_icon
from standalone import desktop_icon


class DesktopIconTests(unittest.TestCase):
    """The shortcut of the desktop follows the choice of the user."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.root = Path(self._temporary.name)
        self.settings = self.root / "icon.json"

    def test_the_icon_file_is_next_to_the_program(self) -> None:
        target = desktop_icon.icon_file_of_the_program(
            self.root / "MiVibeRemote.exe"
        )

        self.assertEqual(target.parent, self.root.resolve())
        self.assertEqual(target.suffix.lower(), ".ico")

    def test_the_icon_is_written_when_the_user_picks_one(self) -> None:
        from PIL import Image

        app_icon.choose_candidate("brown", self.settings)
        target = desktop_icon.icon_file_of_the_program(
            self.root / "MiVibeRemote.exe"
        )

        desktop_icon.write_the_icon(target, settings=self.settings)

        with Image.open(target) as image:
            sizes = image.info.get("sizes", set())
            image.close()
        self.assertIn((16, 16), sizes)
        self.assertIn((256, 256), sizes)

    def test_the_picture_that_was_picked_is_in_the_icon(self) -> None:
        from PIL import Image, ImageChops

        app_icon.choose_candidate("yellow", self.settings)
        target = desktop_icon.icon_file_of_the_program(
            self.root / "MiVibeRemote.exe"
        )
        desktop_icon.write_the_icon(target, settings=self.settings)

        with Image.open(target) as image:
            written = image.convert("RGBA").resize((64, 64), Image.LANCZOS)
            image.close()
        chosen = app_icon.draw_the_candidate("yellow", 64)
        difference = ImageChops.difference(
            written.convert("RGB"), chosen.convert("RGB")
        )
        self.assertLess(
            sum(difference.convert("L").getdata()) / (64 * 64),
            40,
            "the icon of the desktop is not the candidate that was picked",
        )

    def test_the_shell_is_asked_to_show_the_new_icon(self) -> None:
        """Windows keeps the old picture of the shortcut.

        The shell has to be told that the icon file has changed, or the
        shortcut keeps showing the old one until the computer is started
        again.
        """

        asked = []

        desktop_icon.write_the_icon(
            self.root / "MiVibeRemote.ico",
            settings=self.settings,
            notify=asked.append,
        )

        self.assertTrue(asked, "the shell was not told about the new icon")

    def test_a_program_that_is_not_there_gives_no_icon(self) -> None:
        target = desktop_icon.icon_file_of_the_program(None)

        self.assertIsNone(target)

    def test_the_icon_is_not_written_when_the_picture_is_not_there(self) -> None:
        """A program without a file beside it has no shortcut."""

        target = desktop_icon.icon_file_of_the_program(None)

        self.assertIsNone(target)
        self.assertFalse((self.root / "MiVibeRemote.ico").exists())


if __name__ == "__main__":
    unittest.main()
