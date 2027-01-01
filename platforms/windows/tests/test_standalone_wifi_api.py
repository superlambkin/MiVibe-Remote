"""The state of the Wi-Fi is shown on the screen.

Two things are shown: the state of the Wi-Fi of this machine, card by
card, and the state of the Wi-Fi of the glasses.  The picture of the
glasses comes over Wi-Fi, so these two tell whether it can come.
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


class WifiStatusApiTests(unittest.TestCase):
    """The screen is told the state of both Wi-Fis."""

    def setUp(self) -> None:
        self._temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self._temporary.cleanup)
        root = Path(self._temporary.name)
        self.config_path = root / "xiaomi.json"
        self.keys_path = root / "xiaomi_keys.json"
        self.config_path.write_text("{}", encoding="utf-8")
        self.keys_path.write_text("{}", encoding="utf-8")
        self.asked: list[str] = []

        def fake_ask(path, payload=None, method="GET", timeout=2.0, ignore_the_cache=False):
            self.asked.append(path)
            if path == "/wifi":
                return {
                    "ok": True,
                    "data": {
                        "interface": "WLAN",
                        "ssid": "DH-wI-7587",
                        "ip": "192.168.1.100",
                        "ap_host": "http://192.168.1.254",
                        "connected": True,
                    },
                }
            return None

        self.original = glass_bridge._ask_json
        glass_bridge._ask_json = fake_ask
        self.addCleanup(setattr, glass_bridge, "_ask_json", self.original)
        self.context = ApiContext(
            config_path=self.config_path,
            keys_path=self.keys_path,
            log_dir=root / "logs",
        )

    def _call(self, method: str, path: str):
        status, payload = handle_request(_Request(method, path, b""), self.context)
        return status, payload.decode("utf-8")

    def test_the_state_of_the_wifi_is_answered(self) -> None:
        status, payload = self._call("GET", "/api/wifi/status")

        self.assertEqual(status, 200)
        self.assertIn("glasses", payload)
        self.assertIn("cards", payload)

    def test_the_state_of_the_glasses_is_told(self) -> None:
        _status, payload = self._call("GET", "/api/wifi/status")

        self.assertIn("DH-wI-7587", payload)
        self.assertIn('"connected": true', payload)
        self.assertIn("/wifi", self.asked)

    def test_the_force_is_passed_to_the_bridge(self) -> None:
        """「今すぐ確認」は、橋に force=1 を届ける。

        Without it the button asks the bridge for the plain answer, and
        the user gets the same cached answer they already had.
        """

        self._call("GET", "/api/wifi/status?force=1")

        self.assertIn("/wifi?force=1", self.asked)

    def test_the_watch_is_passed_to_the_bridge(self) -> None:
        """画面が見ていることも、橋に届ける。"""

        self._call("GET", "/api/wifi/status?watch=1")

        self.assertIn("/wifi?watch=1", self.asked)

    def test_the_cards_of_this_machine_are_told(self) -> None:
        _status, payload = self._call("GET", "/api/wifi/status")

        # The cards of the machine are read from Windows, so the answer
        # has the list of them.
        self.assertIn('"cards"', payload)


if __name__ == "__main__":
    unittest.main()


class BluetoothSettingsTests(unittest.TestCase):
    """The Bluetooth settings of Windows are opened."""

    def test_a_missing_settings_page_is_not_an_error(self) -> None:
        """設定画面が開けなくても、500 にはしない。

        The handler used a logger that web_api does not have, so the
        NameError escaped and the screen got a 500 instead of a plain
        "it did not open".
        """

        from unittest import mock

        from standalone.web_api import _open_bluetooth_settings

        with mock.patch("os.startfile", side_effect=OSError("no such file")):
            answer = _open_bluetooth_settings()

        self.assertIs(answer["opened"], False)


class DoctorRefreshTests(unittest.TestCase):
    """The report of the checks is made again and again."""

    def test_the_background_refresh_starts_again(self) -> None:
        """裏の更新は、終わったあともまた始まる。

        The flag that said "a report is being made" was never lowered,
        so after the first background report no further one was ever
        started and the screen kept showing the old report.
        """

        import time
        from unittest import mock

        from standalone import web_api

        made: list[int] = []

        report = web_api.DoctorReport(fresh_after=0.05)

        def fake_make() -> None:
            made.append(1)

        with mock.patch.object(report, "_make", fake_make):
            for _ in range(6):
                report.payload()
                time.sleep(0.12)

        self.assertGreaterEqual(
            len(made), 3, f"the report was made only {len(made)} times"
        )
