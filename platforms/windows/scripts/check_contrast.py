"""Check the contrast of the text colours against their surfaces.

Usage:
    python scripts/check_contrast.py

The thresholds come from WCAG 2.1: 4.5:1 for body text and 3:1 for
large text and interface borders.
"""

from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
THEME = ROOT / "ui" / "src" / "styles" / "theme.css"


def _channel(value: float) -> float:
    value = value / 255
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def luminance(hex_color: str) -> float:
    raw = hex_color.strip().lstrip("#")
    if len(raw) == 3:
        raw = "".join(char * 2 for char in raw)
    red, green, blue = (int(raw[index : index + 2], 16) for index in (0, 2, 4))
    return (
        0.2126 * _channel(red)
        + 0.7152 * _channel(green)
        + 0.0722 * _channel(blue)
    )


def ratio(first: str, second: str) -> float:
    light, dark = sorted((luminance(first), luminance(second)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def _variables(text: str) -> dict[str, dict[str, str]]:
    blocks: dict[str, dict[str, str]] = {"dark": {}, "light": {}}
    current = "dark"
    for line in text.splitlines():
        if ':root[data-theme="light"]' in line:
            current = "light"
        match = re.match(r"\s*--([a-z0-9-]+):\s*(#[0-9a-fA-F]{3,8});", line)
        if match:
            blocks[current][match.group(1)] = match.group(2)
    return blocks


def main() -> int:
    blocks = _variables(THEME.read_text(encoding="utf-8"))
    failures = 0
    for theme, variables in blocks.items():
        surface = variables.get("ink-900", "#0b0e14")
        card = variables.get("ink-800", "#131924")
        for role in ("text", "text-dim", "text-faint"):
            color = variables.get(role)
            if not color:
                continue
            on_surface = ratio(color, surface)
            on_card = ratio(color, card)
            verdict = "OK " if min(on_surface, on_card) >= 4.5 else "LOW"
            if verdict == "LOW":
                failures += 1
            print(
                f"{verdict} {theme:5} {role:10} {color} "
                f"surface {on_surface:.2f}:1  card {on_card:.2f}:1"
            )
    print(f"\n{failures} colour(s) below 4.5:1")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
