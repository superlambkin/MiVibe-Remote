"""The glasses answer over Bluetooth, and that is told apart from the battery.

The battery is one thing and the connection is another.  The glasses
can answer over Bluetooth and still have no battery to tell, and the
screen must not say "not connected" because of that.
"""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

import standalone.web_api as web_api
import standalone.web_main as web_main


class GlassesConnectionTests(unittest.TestCase):
    """The connection of the glasses comes to the screen on its own."""

    def test_the_state_says_the_glasses_answer_over_bluetooth(self) -> None:
        """The state carries the answer of the Bluetooth."""

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config_path = root / "xiaomi.json"
            config_path.write_text(json.dumps({"address": "AA:BB"}), encoding="utf-8")
            log_dir = root / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            context = web_api.ApiContext(
                config_path=config_path,
                keys_path=root / "xiaomi_keys.json",
                log_dir=log_dir,
                glasses_bluetooth=lambda: True,
            )

            state = web_api.build_state(context)

        self.assertIs(state["glasses_bluetooth"], True)

    def test_the_glasses_are_told_to_be_gone(self) -> None:
        """The state carries the answer when the glasses do not answer."""

        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            config_path = root / "xiaomi.json"
            config_path.write_text(json.dumps({"address": "AA:BB"}), encoding="utf-8")
            log_dir = root / "logs"
            log_dir.mkdir(parents=True, exist_ok=True)
            context = web_api.ApiContext(
                config_path=config_path,
                keys_path=root / "xiaomi_keys.json",
                log_dir=log_dir,
                glasses_bluetooth=lambda: False,
            )

            state = web_api.build_state(context)

        self.assertIs(state["glasses_bluetooth"], False)


class TrayGlassesTests(unittest.TestCase):
    """The tip of the icon says the glasses are there, battery or not."""

    def _lines(self, battery: int | None, bluetooth: bool | None) -> list[str]:
        app = web_main.WebApp()
        app.glasses_battery = battery
        app.glasses_bluetooth = bluetooth
        return app._tray_devices()

    def test_the_glasses_are_told_to_be_there(self) -> None:
        """The glasses answer over Bluetooth, and there is no battery."""

        lines = self._lines(None, True)

        self.assertIn("GL: connected", "\n".join(lines))

    def test_the_glasses_are_told_to_be_gone(self) -> None:
        """The glasses do not answer over Bluetooth."""

        lines = self._lines(None, False)

        self.assertIn("GL: not connected", "\n".join(lines))

    def test_the_battery_is_still_shown(self) -> None:
        """The battery is there, and the glasses are there too."""

        lines = self._lines(40, True)

        self.assertIn("40%", "\n".join(lines))


if __name__ == "__main__":
    unittest.main()
