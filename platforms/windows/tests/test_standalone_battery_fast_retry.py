"""Tests for BatteryWatcher fast startup retry and SSE push."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

SOURCE = Path(__file__).resolve().parents[1] / "source"
if str(SOURCE) not in sys.path:
    sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge, web_main


class _FakeEvents:
    def __init__(self) -> None:
        self.items: list[dict] = []

    def publish(self, event: dict) -> None:
        self.items.append(event)


class _FakeApp:
    def __init__(self) -> None:
        self.glasses_wifi: dict = {}
        self.glasses_battery: int | None = None
        self.glasses_bluetooth: bool | None = None
        self.events = _FakeEvents()

    def _refresh_tray_title(self) -> None:
        pass


class BatteryWatcherFastRetryTests(unittest.TestCase):
    def test_refresh_uses_wifi_bluetooth_connected_and_publishes_event(self) -> None:
        app = _FakeApp()
        watcher = web_main.BatteryWatcher(app, interval=60.0)  # type: ignore[arg-type]
        with patch.object(
            glass_bridge,
            "wifi_state",
            return_value={"connected": False, "bluetooth_connected": True, "pc_bluetooth_present": True},
        ), patch.object(
            glass_bridge,
            "battery",
            return_value={"battery": 88, "bluetooth": False},
        ):
            res = watcher.refresh()
        self.assertTrue(res["bluetooth"])
        self.assertEqual(res["battery"], 88)
        self.assertEqual(len(app.events.items), 1)
        self.assertEqual(app.events.items[0]["type"], "glasses")
        self.assertTrue(app.events.items[0]["bluetooth"])

    def test_run_retries_quickly_when_pc_bt_present_but_ble_not_yet_connected(self) -> None:
        app = _FakeApp()
        watcher = web_main.BatteryWatcher(app, interval=60.0)  # type: ignore[arg-type]
        waits: list[float] = []

        def fake_wait(timeout: float) -> bool:
            waits.append(timeout)
            watcher.stop_event.set()
            return True

        watcher.stop_event.wait = fake_wait  # type: ignore[method-assign]
        with patch.object(
            glass_bridge,
            "wifi_state",
            return_value={"connected": False, "bluetooth_connected": False, "pc_bluetooth_present": True},
        ), patch.object(
            glass_bridge,
            "battery",
            return_value={"battery": None, "bluetooth": False},
        ):
            watcher._run()
        self.assertEqual(waits, [2.0])

    def test_ask_json_clears_offline_backoff_on_success(self) -> None:
        import time

        class _FakeResp:
            def __enter__(self):
                return self

            def __exit__(self, *_args):
                return False

            def read(self) -> bytes:
                return b'{"ok": true}'

        glass_bridge._offline_until = time.monotonic() + 30.0
        self.addCleanup(setattr, glass_bridge, "_offline_until", 0.0)
        with patch.object(glass_bridge.urllib.request, "urlopen", return_value=_FakeResp()):
            res = glass_bridge._ask_json("/wifi?watch=1", ignore_the_cache=True)
        self.assertEqual(res, {"ok": True})
        self.assertEqual(glass_bridge._offline_until, 0.0)

    def test_run_retries_quickly_while_bridge_is_still_starting(self) -> None:
        app = _FakeApp()
        watcher = web_main.BatteryWatcher(app, interval=60.0)  # type: ignore[arg-type]
        waits: list[float] = []

        def fake_wait(timeout: float) -> bool:
            waits.append(timeout)
            watcher.stop_event.set()
            return True

        watcher.stop_event.wait = fake_wait  # type: ignore[method-assign]
        with patch.object(
            glass_bridge,
            "wifi_state",
            return_value={
                "connected": False,
                "bluetooth_connected": False,
                "error": "AIグラスのブリッジが答えません（起動していますか）",
            },
        ), patch.object(
            glass_bridge,
            "battery",
            return_value={"battery": None, "bluetooth": False},
        ):
            watcher._run()
        self.assertEqual(waits, [2.0])


if __name__ == "__main__":
    unittest.main()
