"""The choice of the picture of the program (POC_027A).

The user can pick one of the five candidates, and the tray and the
shortcut of the desktop show it right away.
"""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import app_icon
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


class IconApiTests(unittest.TestCase):
    """The candidates are offered, and the choice is kept."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        root = Path(self._temporary.name)
        self.config_path = root / "xiaomi.json"
        self.keys_path = root / "xiaomi_keys.json"
        self.config_path.write_text("{}", encoding="utf-8")
        self.keys_path.write_text("{}", encoding="utf-8")
        self.settings = root / "icon.json"
        self.icon_home = root / "icons"
        self.written = []
        self.context = ApiContext(
            config_path=self.config_path,
            keys_path=self.keys_path,
            log_dir=root / "logs",
            extra={
                "icon_settings": self.settings,
                "icon_home": self.icon_home,
            },
        )

    def _call(self, method: str, path: str, body: bytes = b""):
        status, payload = handle_request(_Request(method, path, body), self.context)
        return status, payload.decode("utf-8")

    def _call_bytes(self, method: str, path: str, body: bytes = b""):
        status, payload = handle_request(_Request(method, path, body), self.context)
        return status, payload

    def test_the_candidates_are_offered(self) -> None:
        status, payload = self._call("GET", "/api/icon/candidates")

        self.assertEqual(status, 200)
        self.assertIn('"candidates"', payload)
        self.assertIn('"pink"', payload)
        self.assertIn('"yellow"', payload)

    def test_the_picture_of_a_candidate_is_shown(self) -> None:
        status, payload = self._call_bytes("GET", "/api/icon/candidate/pink")

        self.assertEqual(status, 200)
        self.assertEqual(payload[:4], b"\x89PNG")

    def test_a_candidate_that_is_not_there_is_refused(self) -> None:
        status, _payload = self._call("GET", "/api/icon/candidate/no-such-one")

        self.assertEqual(status, 404)

    def test_the_choice_is_kept(self) -> None:
        status, payload = self._call(
            "POST", "/api/icon/choose", b'{"candidate": "brown"}'
        )

        self.assertEqual(status, 200)
        self.assertIn('"brown"', payload)
        self.assertEqual(app_icon.chosen_candidate(self.settings), "brown")

    def test_a_candidate_that_is_not_there_is_refused(self) -> None:
        status, _payload = self._call(
            "POST", "/api/icon/choose", b'{"candidate": "no-such-one"}'
        )

        self.assertEqual(status, 400)

    def test_the_desktop_icon_is_written_when_the_user_picks_one(self) -> None:
        status, _payload = self._call(
            "POST", "/api/icon/choose", b'{"candidate": "orange"}'
        )

        self.assertEqual(status, 200)
        self.assertTrue((self.icon_home / "MiVibeRemote.ico").is_file())


if __name__ == "__main__":
    unittest.main()
