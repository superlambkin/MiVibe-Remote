"""Drive the mock front end and record a shortcut with a real key press.

The test presses the left control together with the right arrow and
checks that the window shows the recorded shortcut.

Usage:
    python scripts/check_key_recorder.py
"""

from __future__ import annotations

from pathlib import Path
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
MOCK = ROOT / "mock-ui" / "index.html"
OUTPUT = ROOT / "docs" / "ui-shots"


def main() -> int:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1400, "height": 900})
        page.goto(MOCK.as_uri())
        page.wait_for_timeout(900)

        # choose the ok button and start the recording
        page.get_by_role("button", name="OK", exact=True).first.click()
        page.wait_for_timeout(300)
        page.get_by_role("button", name="按键录入").click()
        page.wait_for_timeout(300)

        page.keyboard.down("Control")
        page.keyboard.press("ArrowRight")
        page.keyboard.up("Control")
        page.wait_for_timeout(600)

        target = OUTPUT / "key-recorder.png"
        page.screenshot(path=str(target))
        print(f"wrote {target}")

        summary = page.locator(".mapping__summary").inner_text()
        print(f"recorded shortcut: {summary}")
        browser.close()

    if "Left Ctrl" not in summary and "leftctrl" not in summary.lower():
        print("RESULT the shortcut was not recorded")
        return 1
    print("RESULT the shortcut was recorded")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
