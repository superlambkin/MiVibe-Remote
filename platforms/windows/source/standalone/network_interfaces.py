"""The network cards of this machine, with the ones that are used first.

The glasses and the home network are told apart by the network card, so
the user has to pick one.  A machine with two cards has to say which
card is used for which, so the cards are given with the order of the
system: the card that Windows prefers comes first.
"""

from __future__ import annotations

import re
import subprocess


# The line of netsh looks like:
#   20          35        1500  connected     WLAN
# The name is the last part, the metric is the second number, and the
# state is the word before the name.  The word is written in the
# language of the machine, so both of them are known.
_NETSH_LINE = re.compile(r"^\s*\d+\s+(\d+)\s+\d+\s+(\S+)\s+(.*?)\s*$")
_CONNECTED_WORDS = {"connected", "接続"}


def _cards() -> dict[str, tuple[int, bool]]:
    """The cards of Windows with their order and whether they are up.

    The name of a card is the same in every language, but the state is
    not, so both of the words are known.
    """

    found: dict[str, tuple[int, bool]] = {}
    try:
        result = subprocess.run(
            ["netsh", "interface", "ipv4", "show", "interfaces"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return found
    for line in (result.stdout or "").splitlines():
        match = _NETSH_LINE.match(line)
        if match is None:
            continue
        name = match.group(3).strip()
        if not name:
            continue
        try:
            metric = int(match.group(1))
        except ValueError:
            continue
        connected = match.group(2).casefold() in _CONNECTED_WORDS
        found[name] = (metric, connected)
    return found


def _addresses() -> dict[str, bool]:
    """The cards of this machine and whether they have an address."""

    found: dict[str, bool] = {}
    try:
        import socket

        import psutil

        for name, addresses in psutil.net_if_addrs().items():
            has_ip = any(
                getattr(address, "family", None) == socket.AF_INET
                for address in addresses
            )
            found[name] = has_ip
    except Exception:
        pass
    return found


def list_interfaces() -> list[str]:
    """The names of the network cards, the one that is used first first.

    The card that is up comes first, and then the order of Windows (the
    card that the system prefers).  A card that has an address of IPv4
    but is not up is put after the ones that are up.
    """

    cards = _cards()
    addresses = _addresses()
    names = list(cards.keys())
    for name in addresses:
        if name not in names:
            names.append(name)
    names.sort(
        key=lambda name: (
            not cards.get(name, (9999, False))[1],
            not addresses.get(name, False),
            cards.get(name, (9999, False))[0],
            name,
        )
    )
    return names
