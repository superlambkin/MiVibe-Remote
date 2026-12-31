"""The window that tells what this program is.

It shows the name of the program, its version and what it does, and it
can start the update check.  There are no pictures of an author and no
profiles of social media in it, because this program does not have them.
"""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk


BACKGROUND = "#f3f7fc"
NAVY = "#102342"
BLUE = "#1677ff"
TEXT = "#13213a"
MUTED = "#66758a"
WHITE = "#ffffff"
BORDER = "#dce6f2"

DESCRIPTION = (
    "小米蓝牙遥控器 2 Pro を Windows の操作に変えるプログラムです。\n"
    "AI グラスの撮影・音声会話・接続状態も見えます。"
)


def about_window_size(screen_width: int, screen_height: int) -> tuple[int, int]:
    """The size of the window, so it fits on the screen it is opened on."""

    if screen_width <= 0 or screen_height <= 0:
        raise ValueError("screen dimensions must be positive")
    width = min(520, max(320, screen_width - 48), screen_width)
    height = min(360, max(260, screen_height - 96), screen_height)
    return width, height


def about_lines(app_name: str, app_version: str) -> list[str]:
    """The words of the window."""

    return [
        app_name,
        f"バージョン {app_version}",
        DESCRIPTION,
    ]


class AboutWindow:
    """One window that tells what the program is."""

    def __init__(
        self,
        owner: tk.Misc,
        app_name: str,
        app_version: str,
        check_updates: Callable[[], None],
        logger: Callable[[str], None],
    ) -> None:
        self.owner = owner
        self.app_name = app_name
        self.app_version = app_version
        self.check_updates = check_updates
        self.logger = logger
        self.window: tk.Toplevel | None = None

    def show(self) -> None:
        """Show the window, or bring it to the front when it is there."""

        if self.window is not None and self.window.winfo_exists():
            self.window.deiconify()
            self.window.lift()
            self.window.focus_force()
            return
        self._build()

    def _build(self) -> None:
        """Make the window."""

        window = tk.Toplevel(self.owner)
        self.window = window
        window.title(f"このプログラムについて - {self.app_name}")
        window.configure(background=BACKGROUND)
        window.resizable(True, False)
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.bind("<Escape>", lambda _event: self.close())

        width, height = about_window_size(
            window.winfo_screenwidth(), window.winfo_screenheight()
        )
        window.geometry(f"{width}x{height}")

        card = tk.Frame(window, background=WHITE, highlightbackground=BORDER,
                        highlightthickness=1)
        card.pack(fill="both", expand=True, padx=18, pady=18)

        tk.Label(
            card,
            text=self.app_name,
            background=WHITE,
            foreground=NAVY,
            font=("Microsoft YaHei UI", 18, "bold"),
        ).pack(anchor="w")
        tk.Label(
            card,
            text=f"バージョン {self.app_version}",
            background=WHITE,
            foreground=BLUE,
            font=("Microsoft YaHei UI", 11),
        ).pack(anchor="w", pady=(4, 10))
        tk.Label(
            card,
            text=DESCRIPTION,
            background=WHITE,
            foreground=MUTED,
            font=("Microsoft YaHei UI", 10),
            justify="left",
        ).pack(anchor="w", fill="x")

        buttons = ttk.Frame(card)
        buttons.pack(anchor="e", pady=(16, 0))
        ttk.Button(buttons, text="更新を確認", command=self.check_updates).pack(
            side="left", padx=(0, 10)
        )
        ttk.Button(buttons, text="閉じる", command=self.close).pack(side="left")

    def close(self) -> None:
        """Close the window."""

        if self.window is not None:
            try:
                self.window.destroy()
            except tk.TclError as exc:
                self.logger(f"the About window could not be closed: {exc}")
        self.window = None
