"""Drive the window with a browser and check what the user sees (POC_027A).

Usage:
    python scripts/ui_check.py [language]
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:47321"
OUT = Path(__file__).resolve().parents[1] / "docs" / "ui-shots"
FAILURES: list[str] = []

# The label of the restart button in every language of the window.
RESTART_LABELS = {
    "ja": "ブリッジを再起動",
    "zh": "重启桥接",
    "en": "Restart bridge",
}


def check(name: str, condition: bool, detail: str = "") -> None:
    mark = "PASS" if condition else "FAIL"
    print(f"[{mark}] {name}{(' - ' + detail) if detail else ''}")
    if not condition:
        FAILURES.append(name)


def main() -> int:
    language = sys.argv[1] if len(sys.argv) > 1 else "ja"
    OUT.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        browser_context = browser.new_context(
            viewport={"width": 1400, "height": 1000},
            permissions=["clipboard-read", "clipboard-write"],
        )
        page = browser_context.new_page()
        page.goto(f"{BASE}/#buttons")
        page.wait_for_timeout(1500)
        page.evaluate(
            "(language) => window.localStorage.setItem('mivibe.language', language)",
            language,
        )
        page.reload()
        page.wait_for_timeout(1500)

        check("the rail lists eight sections", page.locator(".rail__item").count() == 8)
        check("the status strip shows four values", page.locator(".strip__item").count() == 4)
        check("the saved mappings are listed", page.locator(".savedlist__row").count() >= 1)
        # the saved mappings can be moved by hand
        check(
            "the saved mappings have a number for the place",
            page.locator(".savedlist__point input[type='number']").count() >= 2,
        )
        check(
            "the saved mappings can be moved by one pixel",
            page.locator(".savedlist__point .stepper").count() >= 4,
        )
        # A key that switches the profile names the profile it switches to,
        # and the microphone says what it does.
        cycle_label = {
            "ja": "プリセット切替",
            "zh": "预设切换",
            "en": "Switch profile",
        }.get(language, "プリセット切替")
        saved_text = page.locator(".savedlist__rows").inner_text()
        if cycle_label in saved_text:
            check("the preset switch names its target", "→" in saved_text)
        check(
            "the restart button is present",
            page.get_by_role(
                "button", name=RESTART_LABELS.get(language, "重启桥接")
            ).count()
            == 1,
        )
        check(
            "the profile switch is present",
            page.locator(".actions__button").count() >= 1,
        )
        page.screenshot(path=str(OUT / f"ui-{language}-buttons.png"))

        # the key monitor shows the drawing and lights the pressed key
        page.goto(f"{BASE}/#monitor")
        page.wait_for_timeout(1200)
        check("the monitor draws the remote", page.locator(".remote__svg").count() == 1)
        page.screenshot(path=str(OUT / f"ui-{language}-monitor.png"))

        # the doctor shows its rows
        page.goto(f"{BASE}/#doctor")
        page.wait_for_timeout(2500)
        check("the doctor lists its checks", page.locator(".doctor__row").count() == 7)
        page.screenshot(path=str(OUT / f"ui-{language}-doctor.png"))

        # the settings show the autostart switch
        page.goto(f"{BASE}/#settings")
        page.wait_for_timeout(1200)
        check("the settings show the switches", page.locator(".toggle").count() >= 3)
        check(
            "the save button is hidden while nothing was changed",
            page.locator(".savebar").count() == 0,
        )
        # the voice channel can be picked
        check(
            "the voice input channel can be picked",
            page.locator(".segmented__button").count() >= 2,
        )
        page.screenshot(path=str(OUT / f"ui-{language}-settings.png"))

        # the preset settings have a screen of their own
        page.goto(f"{BASE}/#presets")
        page.wait_for_timeout(1500)
        check(
            "the preset settings show a row for every profile",
            page.locator(".switchrow").count() >= 1,
        )
        check(
            "the preset settings keep the switch target",
            page.locator(".switchtarget").count() == 1,
        )
        check(
            "the preset settings can follow the current app",
            page.locator(".toggle").count() >= 1,
        )
        check(
            "the preset settings offer the applications",
            page.locator(".card", has_text="アプリ").count()
            + page.locator(".card", has_text="应用").count()
            + page.locator(".card", has_text="Applications").count()
            >= 1,
        )
        check(
            "the preset settings offer the target of the switch key",
            page.locator(".switchrow__select").count() >= 1,
        )
        page.screenshot(path=str(OUT / f"ui-{language}-presets.png"))

        # the glasses show their settings and the pictures they took
        page.goto(f"{BASE}/#glass")
        page.wait_for_timeout(2500)
        check(
            "the glasses show their settings",
            page.locator(".glassfield").count() >= 1,
        )
        check(
            "the glasses show the tabs of the settings",
            page.locator(".glasstab").count() == 6,
        )
        check(
            "the pictures of the glasses can be filtered",
            page.locator(".gallerybar__chips .chip").count() >= 3,
        )
        check(
            "the pictures of the glasses have a date filter",
            page.locator('.gallerybar input[type="date"]').count() == 2,
        )
        check(
            "the pictures of the glasses can be chosen",
            page.locator(".gallerybar .btn").count() >= 1,
        )
        check(
            "the glasses show the pictures they took",
            page.locator(".gallery__item").count() >= 1,
        )
        page.screenshot(path=str(OUT / f"ui-{language}-glass.png"))

        # the status screen copies and empties every log
        page.goto(f"{BASE}/#status")
        page.wait_for_timeout(1500)
        check("the logs are listed", page.locator(".log").count() >= 1)
        check(
            "every log offers a copy button",
            page.locator(".logtool").count() >= page.locator(".log").count(),
        )
        check(
            "every log offers a clear button",
            page.locator(".logtool--danger").count() >= page.locator(".log").count(),
        )

        # the copy button puts the shown log on the clipboard
        # A log without a line is skipped, so the check does not depend on
        # what the workers happened to write.
        index = page.evaluate(
            """() => {
                const logs = [...document.querySelectorAll('.log')];
                return logs.findIndex((log) => log.innerText.trim().length > 0);
            }"""
        )
        if index < 0:
            check("the log is on the clipboard", False, "every log is empty")
        else:
            page.locator(".logtool:not(.logtool--danger)").nth(index).click()
            page.wait_for_timeout(600)
            try:
                clipboard = page.evaluate("navigator.clipboard.readText()")
            except Exception:
                clipboard = ""
            expected = page.locator(".log").nth(index).inner_text()
            # The workers keep writing and the browser shows the line ends
            # of the page, so only the beginning is compared.
            def same(text: str) -> str:
                return text.replace("\r\n", "\n").strip()

            check(
                "the log is on the clipboard",
                bool(clipboard) and same(expected)[:100] in same(clipboard),
                f"{len(clipboard)} characters",
            )
        page.screenshot(path=str(OUT / f"ui-{language}-status.png"))

        # the preset switch releases the key that is selected
        page.goto(f"{BASE}/#buttons")
        page.wait_for_timeout(1500)
        summary = page.locator(".mapping__summary")
        before = summary.inner_text()
        page.get_by_role("button", name=cycle_label).first.click()
        page.wait_for_timeout(600)
        check(
            "the preset switch releases the selected key",
            summary.inner_text() != before,
            f"{before} -> {summary.inner_text()}",
        )

        browser.close()

    print("-" * 64)
    if FAILURES:
        print(f"RESULT {len(FAILURES)} check(s) failed: {', '.join(FAILURES)}")
        return 1
    print("RESULT every check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
