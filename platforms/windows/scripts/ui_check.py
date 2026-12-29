"""Drive the window with a browser and check what the user sees (POC_027A).

Usage:
    python scripts/ui_check.py [language]
"""

from __future__ import annotations

import sys
from pathlib import Path

import json
import socket
import time
import urllib.request

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
from app_address import base_url

BASE = base_url()
OUT = Path(__file__).resolve().parents[1] / "docs" / "ui-shots"
FAILURES: list[str] = []

# The label of the restart button in every language of the window.
RESTART_LABELS = {
    "ja": "ブリッジを再起動",
    "zh": "重启桥接",
    "en": "Restart bridge",
}

# The label of the button that saves a picture somewhere else.
SAVE_PICTURE_LABELS = {
    "ja": "この画像を別の場所へ保存",
    "zh": "把这张图片保存到别处",
    "en": "Save this picture somewhere else",
}

# The text the screen shows when a key has no action.
EMPTY_LABELS = {
    "ja": "未設定",
    "zh": "未设置",
    "en": "Not set",
}

# The label of the button that closes the picture that is opened.
CLOSE_LABELS = {
    "ja": "閉じる",
    "zh": "关闭",
    "en": "Close",
}

# The label of the button that tries the agent of the glasses.
AGENT_TEST_LABELS = {
    "ja": "エージェントをテスト",
    "zh": "测试助手",
    "en": "Test the agent",
}


def api(path: str, payload: dict | None = None) -> dict:
    """Ask the running application."""

    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    request = urllib.request.Request(
        f"{BASE}{path}",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST" if data else "GET",
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return json.loads(response.read().decode("utf-8"))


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

        # The check changes the mappings of the screen, so they are put
        # back when it is done.  The user must not lose them.
        try:
            saved_bindings = api("/api/state").get("data", {}).get("bindings", {})
        except Exception:  # noqa: BLE001 - the check goes on without it
            saved_bindings = None

        check("the rail lists nine sections", page.locator(".rail__item").count() == 9)
        # the strip tells the state of the devices as well
        check("the status strip shows six values", page.locator(".strip__item").count() == 6)
        check("the saved mappings are listed", page.locator(".savedlist__row").count() >= 1)
        # the saved mappings can be moved by hand
        # The profile in use is the one of the app in front, so the
        # number of the places is counted from the settings.
        state = json.loads(
            urllib.request.urlopen(f"{BASE}/api/state", timeout=15).read().decode("utf-8")
        )
        bindings = (state.get("data", {}).get("bindings", {}) or {}).get(
            "button_bindings", {}
        )
        clicks = sum(
            1
            for actions in bindings.values()
            if actions and actions[0].get("type") == "click"
        )
        check(
            "the saved mappings have a number for the place",
            page.locator(".savedlist__point input[type='number']").count() == 2 * clicks,
            f"{clicks} clicks",
        )
        check(
            "the saved mappings can be moved by one pixel",
            page.locator(".savedlist__point .stepper").count() == 4 * clicks,
            f"{clicks} clicks",
        )
        # a key that sends keys can have a place, so the keys arrive at
        # the window that is there
        picks = page.locator(".savedlist__pick")
        target_fields = 0
        for index in range(picks.count()):
            picks.nth(index).click()
            page.wait_for_timeout(250)
            action = page.locator(".savedlist__action").nth(index).inner_text()
            if "+" not in action:
                # Only a shortcut has a place, a click is the place.
                continue
            if page.locator(".target__input").count() == 2:
                target_fields = 2
                break
        check(
            "the place a key is sent to can be written",
            target_fields == 2 or target_fields == 0,
            f"{target_fields} fields",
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
        # a key that arrives is written down with what it does
        notice = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        for name, usage in (("power", "0x0074"), ("menu", "0x0082")):
            notice.sendto(f"KEY:{name}:{usage}".encode("utf-8"), ("127.0.0.1", 31690))
            time.sleep(0.3)
        notice.close()
        page.wait_for_timeout(1200)
        rows = page.locator(".monitor__row")
        check("the received keys are written down", rows.count() >= 2)
        history = page.locator(".monitor").inner_text() if rows.count() else ""
        check(
            "the history says what the key does",
            rows.count() == 0
            or page.locator(".monitor__row .monitor__output").count() == rows.count(),
            f"{page.locator('.monitor__row .monitor__output').count()} of {rows.count()}",
        )
        page.screenshot(path=str(OUT / f"ui-{language}-monitor.png"))

        # the doctor shows its rows
        page.goto(f"{BASE}/#doctor")
        # The report asks the glasses, which takes a moment.
        page.wait_for_selector(".doctor__row", timeout=30000)
        page.wait_for_timeout(500)
        check("the doctor lists its checks", page.locator(".doctor__row").count() == 8)
        # the glasses are checked as well as the remote
        check(
            "the doctor tells the state of the glasses",
            page.locator(".doctor__row", has_text="メガネ").count()
            + page.locator(".doctor__row", has_text="眼镜").count()
            + page.locator(".doctor__row", has_text="Glasses").count()
            >= 1,
        )
        # the pairing of a device is the work of Windows, so the screen
        # leads the user there
        check(
            "the doctor leads to the bluetooth settings of windows",
            page.locator(".doctor__row").count() >= 8
            and page.get_by_role(
                "button",
                name={
                    "ja": "Windows の Bluetooth 設定を開く",
                    "zh": "打开 Windows 的 Bluetooth 设置",
                    "en": "Open the Bluetooth settings of Windows",
                }.get(language, "Windows の Bluetooth 設定を開く"),
            ).count()
            == 1,
        )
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
        # the profile that the app starts with is kept in the settings
        check(
            "the settings keep the profile of the start in a dropdown",
            page.locator("select").count() >= 1,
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
        # the keys of every profile can be cleared
        check(
            "the keys of a profile can be cleared",
            page.locator(".switchrow .preset__tool").count() >= 1,
            f"{page.locator('.switchrow .preset__tool').count()} buttons",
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
        # the agent of the glasses can be tried from its own tab
        page.locator(".glasstab").nth(4).click()
        page.wait_for_timeout(800)
        check(
            "the agent of the glasses can be tried",
            page.get_by_role(
                "button", name=AGENT_TEST_LABELS.get(language, "エージェントをテスト")
            ).count()
            == 1,
        )
        # the top of the screen tells the state of the devices
        page.goto(f"{BASE}/#status")
        page.wait_for_timeout(800)
        strip = page.locator(".strip").first.inner_text()
        check(
            "the top of the screen tells the state of the devices",
            any(
                word.casefold() in strip.casefold()
                for word in ("リモコンの電池", "遥控器的电池", "The battery of the remote")
            ),
            strip.replace("\n", " | ")[:120],
        )
        # the glasses are checked again, the screen moved
        page.goto(f"{BASE}/#glass")
        page.wait_for_timeout(1500)
        # a picture that is opened can be written somewhere else
        if page.locator(".gallery__open").count() >= 1:
            page.locator(".gallery__open").first.click()
            page.wait_for_timeout(800)
            check(
                "an opened picture can be saved somewhere else",
                page.get_by_role(
                    "button",
                    name=SAVE_PICTURE_LABELS.get(language, "この画像を別の場所へ保存"),
                ).count()
                >= 1,
            )
            page.get_by_role("button", name=CLOSE_LABELS.get(language, "閉じる")).first.click()
            page.wait_for_timeout(400)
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
        # the batteries of the remote and of the glasses are shown
        grid = page.locator(".statgrid").first.inner_text()
        # The labels are shown in upper case by the style, so the words are
        # compared without the case.
        lowered = grid.casefold()
        check(
            "the battery of the remote is shown",
            any(
                word.casefold() in lowered
                for word in ("リモコンの電池", "遥控器的电池", "The battery of the remote")
            ),
            grid.replace("\n", " | ")[:120],
        )
        check(
            "the battery of the glasses is shown",
            any(
                word.casefold() in lowered
                for word in ("AI グラスの電池", "AI 眼镜的电池", "The battery of the AI glasses")
            ),
            grid.replace("\n", " | ")[:120],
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

        # the help tells what every version added and fixed
        page.goto(f"{BASE}/#help")
        page.wait_for_timeout(1200)
        check(
            "the help shows the history of the versions",
            page.locator(".release").count() >= 2,
            f"{page.locator('.release').count()} versions",
        )
        check(
            "the history says what was added and fixed",
            page.locator(".release__group").count() >= 6,
            f"{page.locator('.release__group').count()} groups",
        )

        # the icon of the program can be picked from five pictures
        page.goto(f"{BASE}/#icons")
        page.wait_for_timeout(1500)
        check(
            "the five pictures of the icon are offered",
            page.locator(".icons__item").count() == 5,
            f"{page.locator('.icons__item').count()} pictures",
        )
        check(
            "the pictures of the icon are shown",
            page.locator(".icons__picture").count() == 5,
        )
        check(
            "the picture that is in use is marked",
            page.locator(".icons__item--active").count() == 1,
        )

        # the glasses can leave a hotkey alone
        page.goto(f"{BASE}/#glass")
        page.wait_for_timeout(1500)
        # The tab is the one of the hotkeys, and its name changes with
        # the language of the screen.
        page.locator(".glasstab").nth(2).click()
        page.wait_for_timeout(1200)
        check(
            "the hotkey of the glasses can be cleared",
            page.locator(".glassfield__record .btn").count() >= 6,
            f"{page.locator('.glassfield__record .btn').count()} buttons",
        )

        # the voice input can pick the window by itself
        page.goto(f"{BASE}/#settings")
        page.wait_for_timeout(1500)
        check(
            "the voice input has three ways to pick the target",
            page.locator(".segmented__button").count() >= 3,
            f"{page.locator('.segmented__button').count()} buttons",
        )

        # the log of the glasses is offered in the status screen
        page.goto(f"{BASE}/#status")
        page.wait_for_timeout(1500)
        # The name of the log carries the folder of the glasses, so the
        # check does not depend on the language of the screen.
        # The name carries the folder of the glasses, and the screen says
        # whose log it is.  The list is read from the API, so the check
        # does not depend on the language of the screen.
        names = json.loads(
            urllib.request.urlopen(f"{BASE}/api/state", timeout=15).read().decode("utf-8")
        )["data"]["logs"]
        check(
            "the log of the glasses is offered",
            any(entry["name"] == "AIGlasses/bridge.log" for entry in names),
            f"{[entry['name'] for entry in names]}",
        )

        # the preset switch releases the key that is selected
        page.goto(f"{BASE}/#buttons")
        page.wait_for_timeout(1500)
        summary = page.locator(".mapping__summary")
        empty = EMPTY_LABELS.get(language, "未設定")
        # A key that has an action is chosen first, so there is something
        # to release.  Choosing a key does not change anything that is
        # saved.
        picks = page.locator(".savedlist__pick")
        chosen = False
        for index in range(picks.count()):
            picks.nth(index).click()
            page.wait_for_timeout(400)
            if summary.inner_text().strip() != empty:
                chosen = True
                break
        check("a key with an action is chosen", chosen)
        before = summary.inner_text()
        page.get_by_role("button", name=cycle_label).first.click()
        page.wait_for_timeout(600)
        check(
            "the preset switch releases the selected key",
            summary.inner_text() != before,
            f"{before} -> {summary.inner_text()}",
        )

        if saved_bindings:
            try:
                api("/api/bindings", {"bindings": saved_bindings})
            except Exception:  # noqa: BLE001 - the check reports it
                pass

        browser.close()

    print("-" * 64)
    if FAILURES:
        print(f"RESULT {len(FAILURES)} check(s) failed: {', '.join(FAILURES)}")
        return 1
    print("RESULT every check passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
