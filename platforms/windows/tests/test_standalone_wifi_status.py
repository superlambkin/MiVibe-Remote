"""The Wi-Fi of this machine, card by card.

The state of the Wi-Fi is the first thing to look at when a picture of
the glasses does not come: the card has to be on the glasses' network,
and it has to be connected.  So the state of every card is read here.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE))

from standalone import wifi_status

# The answer of netsh on a machine with two cards.
NETSH = """There are 2 interfaces on the system:

    Name                   : WLAN
    Description            : Intel(R) Wi-Fi 6E AX211 160MHz
    GUID                   : c9fc1c9a-d54a-44c5-9064-6232f97035e2
    Physical address       : AA:BB:CC:DD:EE:FF
    Interface type         : Primary
    State                  : connected
    SSID                   : MaayaKentoLab_5G
    AP BSSID               : AA:BB:CC:DD:EE:FF
    Band                   : 5 GHz
    Channel                : 124
    Network type           : Infrastructure
    Radio type             : 802.11ax
    Authentication         : WPA2-Personal
    Cipher                 : CCMP
    Connection mode        : Auto Connect
    Receive rate (Mbps)    : 721
    Transmit rate (Mbps)   : 360
    Signal                 : 72%
    Profile                : MaayaKentoLab_5G

    Name                   : WLAN 2
    Description            : 802.11ac Wireless LAN Card
    GUID                   : 7c544db9-5415-4dda-a2fb-04edadb0cefa
    Physical address       : AA:BB:CC:DD:EE:FF
    Interface type         : Primary
    State                  : disconnected
"""


class WifiStatusTests(unittest.TestCase):
    """The state of every card is read."""

    def test_every_card_is_told(self) -> None:
        cards = wifi_status.parse_interfaces(NETSH)

        self.assertEqual([card["name"] for card in cards], ["WLAN", "WLAN 2"])

    def test_the_connected_card_is_told(self) -> None:
        cards = wifi_status.parse_interfaces(NETSH)

        self.assertTrue(cards[0]["connected"])
        self.assertEqual(cards[0]["ssid"], "MaayaKentoLab_5G")
        self.assertEqual(cards[0]["band"], "5 GHz")
        self.assertEqual(cards[0]["channel"], 124)
        self.assertEqual(cards[0]["signal"], 72)

    def test_the_card_that_is_not_connected_is_told(self) -> None:
        cards = wifi_status.parse_interfaces(NETSH)

        self.assertFalse(cards[1]["connected"])
        self.assertEqual(cards[1]["ssid"], "")

    def test_the_wireless_cards_are_only_told(self) -> None:
        cards = wifi_status.parse_interfaces(NETSH)

        self.assertTrue(all(card["wireless"] for card in cards))

    def test_a_text_without_cards_gives_nothing(self) -> None:
        self.assertEqual(wifi_status.parse_interfaces(""), [])
        self.assertEqual(wifi_status.parse_interfaces("no cards here"), [])

    def test_the_cards_of_the_machine_are_told(self) -> None:
        # The machine may have no wireless card, so the answer is a list
        # and not an error.
        cards = wifi_status.wifi_interfaces()

        self.assertIsInstance(cards, list)


if __name__ == "__main__":
    unittest.main()
