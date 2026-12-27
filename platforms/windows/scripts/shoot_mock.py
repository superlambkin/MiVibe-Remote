"""Capture the mock front end in a chosen language (POC_027A).

Usage:
    python scripts/shoot_mock.py [output-directory] [language]

The language is stored in the browser, so the script sets it before the
page reloads.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
MOCK = ROOT / "mock-ui" / "index.html"
OUTPUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs" / "ui-shots"
LANGUAGE = sys.argv[2] if len(sys.argv) > 2 else "en"

SECTIONS = ["buttons", "settings", "doctor", "status", "help"]


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        page.goto(MOCK.as_uri())
        page.evaluate(
            "(language) => window.localStorage.setItem('mivibe.language', language)",
            LANGUAGE,
        )
        page.reload()
        page.wait_for_timeout(1200)

        for theme in ("dark", "light"):
            page.evaluate(
                "(theme) => { document.documentElement.dataset.theme = theme; "
                "window.localStorage.setItem('mivibe.theme', theme); }",
                theme,
            )
            page.wait_for_timeout(250)
            for section in SECTIONS:
                page.evaluate(
                    "(section) => { window.location.hash = section; }", section
                )
                page.wait_for_timeout(700)
                target = OUTPUT / f"{LANGUAGE}-{theme}-{section}.png"
                page.screenshot(path=str(target))
                print(f"wrote {target}")
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
