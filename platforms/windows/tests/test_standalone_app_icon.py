"""The picture of the application and the marker on the screen (POC_027A).

The icon is a little face, and the marker shows where a click on the
screen was recorded.
"""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone.app_icon import draw_icon, write_icon
from standalone.web_api import ApiContext, handle_request


class _Request:
    """Minimal request stand-in for the API handler."""

    def __init__(self, method: str, path: str, body: bytes = b"") -> None:
        self.command = method
        self.path = path
        self.rfile = _Body(body)
        self.headers = {"Content-Length": str(len(body))}


class _Body:
    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read(self, size: int = -1) -> bytes:
        return self._payload


class AppIconTests(unittest.TestCase):
    """The tray and the installer share one picture."""

    def test_the_icon_has_the_size_that_is_asked_for(self) -> None:
        image = draw_icon(64)

        self.assertEqual(image.size, (64, 64))

    def test_the_icon_is_drawn_for_every_size(self) -> None:
        for size in (16, 32, 64, 256):
            self.assertEqual(draw_icon(size).size, (size, size))

    def test_the_icon_file_carries_every_size(self) -> None:
        from PIL import Image

        with tempfile.TemporaryDirectory() as temporary:
            path = write_icon(Path(temporary) / "MiVibeRemote.ico")

            image = Image.open(path)
            try:
                sizes = image.info.get("sizes", set())
            finally:
                # The file stays open until the picture is closed, and the
                # folder cannot be removed while it is open.
                image.close()

        for size in (16, 32, 48, 64, 128, 256):
            self.assertIn((size, size), sizes)

    def test_the_icon_of_the_package_is_found(self) -> None:
        from standalone.app_icon import icon_path

        path = icon_path()

        self.assertTrue(path.name.endswith(".ico"))
        self.assertTrue(path.is_file(), path)

    def test_the_picture_of_the_application_is_found(self) -> None:
        from standalone.app_icon import picture_path

        path = picture_path()

        self.assertTrue(path.name.endswith(".ico"))
        self.assertTrue(path.is_file(), path)

    def test_the_icon_comes_from_the_picture(self) -> None:
        # The picture of the girl is the icon of the program.  The icon
        # of the program follows the candidate that the user picked, so
        # the comparison is with that candidate and not with the face of
        # the fallback.  The choice of the user is not read here, so the
        # test does not change with the state of the machine.
        import tempfile
        from pathlib import Path

        from PIL import Image, ImageChops

        from standalone.app_icon import (
            DEFAULT_CANDIDATE,
            draw_a_face,
            draw_icon,
            draw_the_candidate,
        )

        with tempfile.TemporaryDirectory() as temporary:
            settings = Path(temporary) / "icon.json"
            drawn = draw_icon(64, settings=settings)

        face = draw_a_face(64)
        picture = draw_the_candidate(DEFAULT_CANDIDATE, 64)

        # The icon is the picture, so it looks like it.
        difference = ImageChops.difference(
            drawn.convert("RGB"), picture.convert("RGB")
        )
        self.assertLess(
            sum(difference.convert("L").getdata()) / (64 * 64),
            24,
            "the icon is not the picture",
        )
        # The face of the fallback is a different picture, so the icon
        # cannot be the face.
        difference = ImageChops.difference(drawn.convert("RGB"), face.convert("RGB"))
        self.assertGreater(
            sum(difference.convert("L").getdata()) / (64 * 64),
            24,
            "the icon is the fallback face",
        )

    def test_a_face_is_drawn_when_the_picture_is_not_there(self) -> None:
        from PIL import Image

        from standalone.app_icon import draw_a_face

        image = draw_a_face(64)

        self.assertEqual(image.size, (64, 64))


class MarkerApiTests(unittest.TestCase):
    """A point of a click on the screen can be shown again."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        root = Path(self._temporary.name)
        self.config_path = root / "xiaomi.json"
        self.keys_path = root / "xiaomi_keys.json"
        self.config_path.write_text("{}", encoding="utf-8")
        self.keys_path.write_text("{}", encoding="utf-8")
        self.context = ApiContext(
            config_path=self.config_path,
            keys_path=self.keys_path,
            log_dir=root / "logs",
        )

    def _call(self, method: str, path: str, body: bytes = b""):
        status, payload = handle_request(_Request(method, path, body), self.context)
        return status, payload.decode("utf-8")

    def test_a_point_is_answered(self) -> None:
        status, payload = self._call(
            "POST", "/api/screen/marker", b'{"x": 100, "y": 200}'
        )

        self.assertEqual(status, 200)
        self.assertIn('"shown": true', payload)

    def test_a_point_without_numbers_is_refused(self) -> None:
        status, _payload = self._call(
            "POST", "/api/screen/marker", b'{"x": "a", "y": 2}'
        )

        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
