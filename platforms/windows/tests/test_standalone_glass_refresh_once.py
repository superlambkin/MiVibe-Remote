"""The glasses are asked once when the answer is read again.

The user asks for a new answer with a click, and the glasses are
looked for over Bluetooth.  That takes a moment, so it is done once
and the battery is taken from the same contact.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import glass_bridge
from standalone import web_main


class RefreshOnceTests(unittest.TestCase):
    """The glasses are asked once, not twice."""

    def test_the_wifi_is_asked_first_and_the_battery_after(self) -> None:
        calls: list[str] = []

        def fake_wifi_state(force: bool = False, watch: bool = False) -> dict:
            calls.append(f"wifi:{force}")
            return {"connected": False, "ssid": "", "interface": ""}

        def fake_battery(fresh: bool = False, watch: bool = False) -> dict:
            calls.append(f"battery:{fresh}")
            return {"battery": 42, "error": "", "bluetooth": True}

        app = web_main.WebApp()
        app.glasses_wifi = {}

        with mock.patch.object(
            glass_bridge, "wifi_state", fake_wifi_state
        ), mock.patch.object(
            glass_bridge, "battery", fake_battery
        ):
            answer = app.battery.refresh(force=True)

        # The glasses are asked once, and the battery comes from the
        # same contact.
        self.assertEqual(calls, ["wifi:True", "battery:False"])
        self.assertEqual(answer["battery"], 42)
        self.assertIs(answer["bluetooth"], True)

    def test_a_normal_refresh_tells_the_bridge_it_is_watching(self) -> None:
        """普段の更新は「見ている」と橋に伝える。

        Without it the bridge waits for the sleep time, and the strip
        would say "not connected" for half an hour while the glasses
        are in fact there.
        """

        seen: dict[str, bool] = {}

        def fake_wifi_state(force: bool = False, watch: bool = False) -> dict:
            seen["force"] = force
            seen["watch"] = watch
            return {"connected": False, "ssid": "", "interface": ""}

        def fake_battery(fresh: bool = False, watch: bool = False) -> dict:
            seen["battery_watch"] = watch
            return {"battery": None, "error": "", "bluetooth": False}

        app = web_main.WebApp()
        app.glasses_wifi = {}

        with mock.patch.object(
            glass_bridge, "wifi_state", fake_wifi_state
        ), mock.patch.object(
            glass_bridge, "battery", fake_battery
        ):
            app.battery.refresh()

        self.assertIs(seen["watch"], True)
        self.assertIs(seen["force"], False)
        self.assertIs(seen["battery_watch"], True)


if __name__ == "__main__":
    unittest.main()
