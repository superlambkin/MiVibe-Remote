"""The pictures of the glasses can be seen well.

The list shows small pictures, so it is quick.  The picture that is
opened has to be the real one, so the details can be seen.  And the
pictures can be walked through, one after the other.
"""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge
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


class FullPictureTests(unittest.TestCase):
    """The real picture can be asked for."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        root = Path(self._temporary.name)
        self.captures = root / "captures"
        self.captures.mkdir()
        from PIL import Image

        Image.new("RGB", (400, 300), (10, 90, 200)).save(
            self.captures / "pic_1.jpg", "JPEG"
        )
        self.config_path = root / "xiaomi.json"
        self.keys_path = root / "xiaomi_keys.json"
        self.config_path.write_text("{}", encoding="utf-8")
        self.keys_path.write_text("{}", encoding="utf-8")
        self.original_captures = glass_bridge.captures_dir
        glass_bridge.captures_dir = lambda: self.captures
        self.addCleanup(setattr, glass_bridge, "captures_dir", self.original_captures)
        self.context = ApiContext(
            config_path=self.config_path,
            keys_path=self.keys_path,
            log_dir=root / "logs",
        )

    def _call(self, method: str, path: str):
        status, payload = handle_request(_Request(method, path, b""), self.context)
        return status, payload

    def test_the_small_picture_is_shown_in_the_list(self) -> None:
        from PIL import Image
        import io

        status, body = self._call("GET", "/api/glass/captures/pic_1.jpg")

        self.assertEqual(status, 200)
        with Image.open(io.BytesIO(body)) as image:
            self.assertEqual(max(image.size), glass_bridge.THUMBNAIL_EDGE)

    def test_the_real_picture_is_shown_when_it_is_asked(self) -> None:
        from PIL import Image
        import io

        status, body = self._call("GET", "/api/glass/captures/pic_1.jpg?full=1")

        self.assertEqual(status, 200)
        with Image.open(io.BytesIO(body)) as image:
            self.assertEqual(image.size, (400, 300))


if __name__ == "__main__":
    unittest.main()
