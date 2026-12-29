"""The picture of the program and the candidates of it (POC_027A).

The picture of the girl is the icon of the program.  There are five
candidates, so the user can pick the one that is the clearest, and the
desktop shortcut follows the choice.
"""

from __future__ import annotations

from pathlib import Path
import json
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import app_icon


class IconCandidateTests(unittest.TestCase):
    """The candidates of the picture."""

    def test_there_are_five_candidates(self) -> None:
        names = app_icon.candidate_names()

        self.assertEqual(len(names), 5)
        self.assertEqual(len(set(names)), 5)

    def test_every_candidate_has_a_picture(self) -> None:
        for name in app_icon.candidate_names():
            picture = app_icon.candidate_picture(name)

            self.assertTrue(picture.is_file(), picture)
            self.assertEqual(picture.suffix.lower(), ".png")

    def test_every_candidate_can_be_drawn(self) -> None:
        for name in app_icon.candidate_names():
            image = app_icon.draw_the_candidate(name, 64)

            self.assertEqual(image.size, (64, 64))

    def test_a_candidate_that_is_not_there_is_refused(self) -> None:
        with self.assertRaises(ValueError):
            app_icon.draw_the_candidate("no-such-candidate", 64)


class IconChoiceTests(unittest.TestCase):
    """The candidate that the user picked."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.settings = Path(self._temporary.name) / "icon.json"

    def test_the_first_candidate_is_the_one_to_start_with(self) -> None:
        self.assertEqual(
            app_icon.chosen_candidate(self.settings),
            app_icon.DEFAULT_CANDIDATE,
        )

    def test_the_choice_is_kept(self) -> None:
        app_icon.choose_candidate("orange", self.settings)

        self.assertEqual(app_icon.chosen_candidate(self.settings), "orange")

    def test_the_choice_is_kept_when_the_program_starts_again(self) -> None:
        app_icon.choose_candidate("silver", self.settings)

        self.assertEqual(app_icon.chosen_candidate(self.settings), "silver")

    def test_a_damaged_file_gives_the_first_candidate(self) -> None:
        self.settings.write_text("not json at all", encoding="utf-8")

        self.assertEqual(
            app_icon.chosen_candidate(self.settings),
            app_icon.DEFAULT_CANDIDATE,
        )

    def test_a_candidate_that_is_not_there_gives_the_first_one(self) -> None:
        self.settings.write_text(
            json.dumps({"candidate": "no-such-candidate"}), encoding="utf-8"
        )

        self.assertEqual(
            app_icon.chosen_candidate(self.settings),
            app_icon.DEFAULT_CANDIDATE,
        )

    def test_a_candidate_that_is_not_there_is_not_kept(self) -> None:
        with self.assertRaises(ValueError):
            app_icon.choose_candidate("no-such-candidate", self.settings)


class ThePictureOfTheProgramTests(unittest.TestCase):
    """The icon of the program follows the choice of the user."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        self.root = Path(self._temporary.name)
        self.settings = self.root / "icon.json"

    def test_the_icon_is_the_candidate_that_was_picked(self) -> None:
        from PIL import Image, ImageChops

        app_icon.choose_candidate("orange", self.settings)

        drawn = app_icon.draw_icon(64, settings=self.settings)
        chosen = app_icon.draw_the_candidate("orange", 64)
        difference = ImageChops.difference(
            drawn.convert("RGB"), chosen.convert("RGB")
        )
        self.assertLess(
            sum(difference.convert("L").getdata()) / (64 * 64),
            24,
            "the icon is not the candidate that was picked",
        )

    def test_the_icon_is_readable_when_it_is_small(self) -> None:
        """A pale picture cannot be seen in the tray.

        The small icon is made from the candidate, and it has to have
        colours that are strong enough to be told apart from the
        background of the tray.
        """

        from PIL import Image, ImageStat

        for name in app_icon.candidate_names():
            small = app_icon.draw_the_candidate(name, 16).convert("RGB")
            colours = ImageStat.Stat(small).stddev

            # The colours of the icon must differ from each other, or the
            # icon looks like one flat piece.
            self.assertGreater(
                max(colours),
                18,
                f"the icon of {name} is flat and cannot be seen",
            )

    def test_the_icon_of_the_desktop_is_written(self) -> None:
        from PIL import Image

        target = self.root / "MiVibeRemote.ico"

        app_icon.write_the_desktop_icon(target, settings=self.settings)

        with Image.open(target) as image:
            sizes = image.info.get("sizes", set())
            image.close()
        for size in (16, 32, 48, 64, 128, 256):
            self.assertIn((size, size), sizes)


if __name__ == "__main__":
    unittest.main()
