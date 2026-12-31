from __future__ import annotations

import hashlib
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

WINDOWS = Path(__file__).resolve().parents[1]
SOURCE = WINDOWS / "source"
ABOUT_ASSETS = WINDOWS.parent / "shared" / "about"
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from standalone.about_info import (
    ABOUT_IMAGE_FILENAMES,
    SOCIAL_PROFILES,
    WECHAT_ID,
    about_image_path,
    about_resource_root,
    load_about_image,
)
from standalone.about_window import (
    AboutWindow,
    about_window_size,
    detail_window_size,
)


class AboutResourceTests(unittest.TestCase):
    def test_repeated_show_activates_existing_toplevel(self) -> None:
        existing = mock.Mock()
        existing.winfo_exists.return_value = 1
        about = AboutWindow(
            mock.Mock(),
            "MiVibe Remote",
            "0.1.18",
            mock.Mock(),
            mock.Mock(),
        )
        about.window = existing
        with mock.patch.object(about, "_build") as build:
            about.show()
        build.assert_not_called()
        existing.deiconify.assert_called_once_with()
        existing.lift.assert_called_once_with()
        existing.focus_force.assert_called_once_with()

    def test_preferred_size_is_constrained_to_the_screen(self) -> None:
        self.assertEqual(about_window_size(1920, 1080), (680, 700))
        self.assertEqual(about_window_size(640, 480), (592, 384))
        self.assertEqual(about_window_size(300, 300), (300, 300))
        self.assertEqual(detail_window_size(1920, 1080), (760, 820))
        self.assertEqual(detail_window_size(640, 480), (592, 400))
        self.assertEqual(detail_window_size(300, 300), (300, 300))
        with self.assertRaises(ValueError):
            about_window_size(0, 1080)
        with self.assertRaises(ValueError):
            detail_window_size(1920, 0)
