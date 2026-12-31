"""The supervisor of the workers has no window of its own.

The window of the program is the React one.  The supervisor only starts
the workers and keeps them alive, so the window of the older project is
not here any more.
"""

from __future__ import annotations

from pathlib import Path
import unittest
from unittest import mock


SOURCE = Path(__file__).resolve().parents[1] / "source"


class SupervisorTests(unittest.TestCase):
    """The supervisor starts the workers and nothing else."""

    def test_the_supervisor_has_no_window_of_its_own(self) -> None:
        text = (SOURCE / "remote_bridge_hub.py").read_text(encoding="utf-8")

        # The window of the program is the React one.
        self.assertNotIn("import tkinter", text)
        self.assertNotIn("import pystray", text)
        self.assertNotIn("class HubApplication", text)
        self.assertNotIn("tk.Tk", text)

    def test_the_roles_are_still_there(self) -> None:
        # The workers are started by their roles.
        text = (SOURCE / "remote_bridge_hub.py").read_text(encoding="utf-8")

        for role in ("audio", "xiaomi-worker", "xiaomi-settings", "aiglasses-bridge"):
            self.assertIn(f'"{role}"', text, role)

    def test_the_restart_is_answered_with_the_same_number(self) -> None:
        # The program asks for a bridge to be restarted and waits for the
        # answer, so the number of the request comes back with it.
        import json

        from remote_bridge_hub import _answer_the_restart

        manager = mock.Mock()
        manager.bridges = {"xiaomi": mock.Mock()}
        manager.restart.return_value = 4321

        answer = _answer_the_restart(
            manager,
            json.dumps(
                {"op": "restart", "bridge": "xiaomi", "request_id": "r-1"}
            ).encode("utf-8"),
        )

        self.assertIsNotNone(answer)
        self.assertIs(answer["ok"], True)
        self.assertEqual(answer["request_id"], "r-1")
        self.assertEqual(answer["pid"], 4321)

    def test_the_workers_are_still_started(self) -> None:
        text = (SOURCE / "remote_bridge_hub.py").read_text(encoding="utf-8")

        self.assertIn("class BridgeManager", text)
        self.assertIn("class ManagedBridge", text)


if __name__ == "__main__":
    unittest.main()
