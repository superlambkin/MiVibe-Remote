"""The log of the glasses in the state screen (POC_027A).

The bridge of the glasses keeps its own log, and the state screen shows
it beside the logs of the program, so the words of the glasses are not
lost when the window is closed.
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


class GlassesLogTests(unittest.TestCase):
    """The log of the glasses is shown in the state screen."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        root = Path(self._temporary.name)
        self.log_dir = root / "logs"
        self.log_dir.mkdir()
        self.glasses_dir = root / "glasses"
        self.glasses_dir.mkdir()
        (self.log_dir / "bridge.log").write_text(
            "the program wrote this\n", encoding="utf-8"
        )
        (self.glasses_dir / "bridge.log").write_text(
            "the glasses wrote this\n", encoding="utf-8"
        )
        self.config_path = root / "xiaomi.json"
        self.keys_path = root / "xiaomi_keys.json"
        self.config_path.write_text("{}", encoding="utf-8")
        self.keys_path.write_text("{}", encoding="utf-8")
        self.context = ApiContext(
            config_path=self.config_path,
            keys_path=self.keys_path,
            log_dir=self.log_dir,
            extra={"glasses_log_dir": self.glasses_dir},
        )

    def _call(self, method: str, path: str, body: bytes = b""):
        status, payload = handle_request(_Request(method, path, body), self.context)
        return status, payload

    def test_the_log_of_the_glasses_is_shown(self) -> None:
        import json

        status, payload = self._call("GET", "/api/state")
        self.assertEqual(status, 200)
        logs = json.loads(payload.decode("utf-8"))["data"]["logs"]
        names = [entry["name"] for entry in logs]

        self.assertIn("bridge.log", names)
        self.assertIn("AIGlasses/bridge.log", names)

    def test_the_words_of_the_glasses_are_in_the_answer(self) -> None:
        import json

        _status, payload = self._call("GET", "/api/state")
        logs = json.loads(payload.decode("utf-8"))["data"]["logs"]
        entry = next(
            item for item in logs if item["name"] == "AIGlasses/bridge.log"
        )

        self.assertIn("the glasses wrote this", "\n".join(entry["lines"]))

    def test_the_log_of_the_glasses_can_be_emptied(self) -> None:
        status, _payload = self._call(
            "POST", "/api/logs/empty", b'{"name": "AIGlasses/bridge.log"}'
        )

        self.assertEqual(status, 200)
        self.assertEqual(
            (self.glasses_dir / "bridge.log").read_text(encoding="utf-8"), ""
        )
        # The log of the program is not emptied by accident.
        self.assertIn(
            "the program wrote this",
            (self.log_dir / "bridge.log").read_text(encoding="utf-8"),
        )

    def test_a_file_outside_the_logs_is_refused(self) -> None:
        status, _payload = self._call(
            "POST", "/api/logs/empty", b'{"name": "AIGlasses/../../secret.log"}'
        )

        self.assertEqual(status, 400)


class GlassesLogFolderTests(unittest.TestCase):
    """Where the log of the glasses is kept."""

    def test_the_folder_is_the_one_of_the_glasses(self) -> None:
        import os
        import tempfile

        with tempfile.TemporaryDirectory() as temporary:
            original = os.environ.get("APPDATA")
            os.environ["APPDATA"] = temporary
            try:
                folder = glass_bridge.log_directory()
            finally:
                if original is None:
                    os.environ.pop("APPDATA", None)
                else:
                    os.environ["APPDATA"] = original

        self.assertEqual(folder.name, "logs")
        self.assertEqual(folder.parent.name, "AIGlasses")


if __name__ == "__main__":
    unittest.main()
