from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import network_interfaces


class NetworkInterfaceTests(unittest.TestCase):
    """The network cards of the machine, so the user can pick one."""

    def test_the_cards_are_listed(self) -> None:
        names = network_interfaces.list_interfaces()
        self.assertIsInstance(names, list)
        for name in names:
            self.assertIsInstance(name, str)
            self.assertTrue(name.strip())

    def test_the_same_card_is_not_twice(self) -> None:
        names = network_interfaces.list_interfaces()
        self.assertEqual(len(names), len(set(names)))

    def test_the_card_that_is_up_comes_first(self) -> None:
        cards = network_interfaces._cards()
        if not cards:
            self.skipTest("the table of the system could not be read")
        names = network_interfaces.list_interfaces()
        up = [name for name, (_metric, connected) in cards.items() if connected]
        if not up:
            self.skipTest("no card is up")
        for name in up:
            self.assertLess(
                names.index(name),
                len(names),
                f"{name} is missing from the list",
            )
        # The card that is up is before the ones that are not.
        first_down = min(
            (names.index(name) for name in names if name in cards and not cards[name][1]),
            default=len(names),
        )
        for name in up:
            self.assertLess(names.index(name), first_down, name)

    def test_the_wireless_cards_are_known(self) -> None:
        # この機械には WLAN と WLAN 2 がある
        names = network_interfaces.list_interfaces()
        self.assertIn("WLAN", names)
        self.assertIn("WLAN 2", names)

    def test_a_line_of_the_system_is_read(self) -> None:
        # The line looks like:
        #   20          35        1500  connected     WLAN
        line = "  20          35        1500  connected     WLAN"
        import re

        match = re.match(network_interfaces._NETSH_LINE, line)
        assert match is not None
        self.assertEqual(match.group(1), "35")
        self.assertEqual(match.group(2), "connected")
        self.assertEqual(match.group(3), "WLAN")

    def test_a_line_of_a_japanese_system_is_read(self) -> None:
        line = "  20          35        1500  接続           WLAN"
        import re

        match = re.match(network_interfaces._NETSH_LINE, line)
        assert match is not None
        self.assertEqual(match.group(3), "WLAN")


if __name__ == "__main__":
    unittest.main()
