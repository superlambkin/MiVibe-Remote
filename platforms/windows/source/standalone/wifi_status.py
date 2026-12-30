"""The Wi-Fi of this machine, card by card.

The state of the Wi-Fi is the first thing to look at when a picture of
the glasses does not come: the card has to be on the glasses' network,
and it has to be connected.  So the state of every card is read here.
"""

from __future__ import annotations

import re
import subprocess


# The line of netsh that starts a card:
#     Name                   : WLAN
_NAME = re.compile(r"^Name\s*:\s*(.+?)\s*$")
# The line of the state:
#     State                  : connected
_STATE = re.compile(r"^State\s*:\s*(.+?)\s*$")
# The line of the network:
#     SSID                   : MaayaKentoLab_5G
# The line of the band:
#     Band                   : 5 GHz
# The line of the channel:
#     Channel                : 124
# The line of the signal:
#     Signal                 : 72%
_SSID = re.compile(r"^SSID\s*:\s*(.*?)\s*$")
_BAND = re.compile(r"^Band\s*:\s*(.*?)\s*$")
_CHANNEL = re.compile(r"^Channel\s*:\s*(\d+)\s*$")
_SIGNAL = re.compile(r"^Signal\s*:\s*(\d+)\s*%")

# The words of the state are written in the language of the machine.
_CONNECTED_WORDS = {"connected", "接続", "已连接", "verbunden", "conectado"}


def parse_interfaces(text: str) -> list[dict]:
    """Read the cards of the machine from the answer of netsh.

    Every card is told with its name, whether it is connected, and the
    network it is on.  A card that is not connected has no network.
    """

    cards: list[dict] = []
    current: dict | None = None
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        name = _NAME.match(line)
        if name:
            current = {
                "name": name.group(1),
                "connected": False,
                "ssid": "",
                "band": "",
                "channel": 0,
                "signal": 0,
                "wireless": True,
            }
            cards.append(current)
            continue
        if current is None:
            continue
        state = _STATE.match(line)
        if state:
            current["connected"] = state.group(1).casefold() in _CONNECTED_WORDS
            continue
        ssid = _SSID.match(line)
        if ssid:
            current["ssid"] = ssid.group(1)
            continue
        band = _BAND.match(line)
        if band:
            current["band"] = band.group(1)
            continue
        channel = _CHANNEL.match(line)
        if channel:
            current["channel"] = int(channel.group(1))
            continue
        signal = _SIGNAL.match(line)
        if signal:
            current["signal"] = int(signal.group(1))
    return cards


def wifi_interfaces() -> list[dict]:
    """The wireless cards of this machine and their state.

    The answer of Windows is used, so the state is the one the user
    sees.  A machine that has no wireless card gives an empty list and
    not an error.
    """

    try:
        result = subprocess.run(
            ["netsh", "wlan", "show", "interfaces"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return []
    return parse_interfaces(result.stdout or "")


def card_on_the_network(name: str, ssid: str) -> bool:
    """Whether the card with that name is on the network with that name."""

    if not ssid:
        return False
    for card in wifi_interfaces():
        if card["name"].casefold() == name.casefold():
            return bool(card["connected"]) and card["ssid"] == ssid
    return False
