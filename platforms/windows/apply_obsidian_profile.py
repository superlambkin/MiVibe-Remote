"""Create and activate the Obsidian profile of the remote (POC_027A).

The profile carries the mapping that suits Obsidian: the OK and NG buttons
of the quick reply, the previous and next message, the native volume and
the power button that starts Obsidian itself.  The process is also mapped
so the window can follow the application in the foreground.

Usage:
    .venv\\Scripts\\python.exe apply_obsidian_profile.py
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import sys


PROFILE = "obsidian"
OBSIDIAN_EXE = r"C:\Program Files\Obsidian\Obsidian.exe"

BUTTON_BINDINGS = {
    "power": [
        {
            "type": "command",
            "args": [OBSIDIAN_EXE],
            "cwd": str(Path(OBSIDIAN_EXE).parent),
            "label": "Obsidian.exe",
        }
    ],
    "right": [
        {"type": "click", "x": 1696, "y": 975, "button": "left", "label": "点击 OK"}
    ],
    "left": [
        {"type": "click", "x": 1717, "y": 975, "button": "left", "label": "点击 NG"}
    ],
    "up": [
        {
            "type": "click",
            "x": 1890,
            "y": 470,
            "button": "left",
            "label": "点击 上一条",
        }
    ],
    "down": [
        {
            "type": "click",
            "x": 1890,
            "y": 542,
            "button": "left",
            "label": "点击 下一条",
        }
    ],
    "ok": [{"type": "hotkey", "keys": ["ctrl", "enter"], "label": "发送"}],
    "menu": [{"type": "hotkey", "keys": ["ctrl", ","], "label": "Obsidian 设置"}],
    "back": [{"type": "hotkey", "keys": ["backspace"], "hold_ms": 20}],
    "volume_up": [{"type": "hotkey", "keys": ["volume_up"]}],
    "volume_down": [{"type": "hotkey", "keys": ["volume_down"]}],
    "mic": [],
    "home": [],
    "tv": [{"type": "preset_cycle", "label": "循环切换预设"}],
}


def main() -> int:
    appdata = Path(os.environ.get("APPDATA", str(Path.home()))) / "MiVibeRemote"
    config_path = appdata / "xiaomi.json"
    keys_path = appdata / "xiaomi_keys.json"

    config = json.loads(config_path.read_text(encoding="utf-8"))
    keys = json.loads(keys_path.read_text(encoding="utf-8"))

    profiles = keys.setdefault("preset_bindings", {})
    if not isinstance(profiles, dict):
        profiles = {}
        keys["preset_bindings"] = profiles
    profiles[PROFILE] = copy.deepcopy(BUTTON_BINDINGS)

    custom = keys.setdefault("custom_presets", {})
    if not isinstance(custom, dict):
        custom = {}
        keys["custom_presets"] = custom
    custom[PROFILE] = {
        "name": "Obsidian",
        "button_bindings": copy.deepcopy(BUTTON_BINDINGS),
    }

    process_map = config.setdefault("preset_process_map", {})
    if not isinstance(process_map, dict):
        process_map = {}
        config["preset_process_map"] = process_map
    process_map["Obsidian.exe"] = PROFILE

    config["active_preset"] = PROFILE
    # The schema decides whether the custom profiles survive the next load.
    keys["mapping_schema_version"] = 3
    keys["button_bindings"] = copy.deepcopy(BUTTON_BINDINGS)

    config_path.write_text(
        json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    keys_path.write_text(
        json.dumps(keys, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"profile {PROFILE} created and activated")
    print(f"buttons: {', '.join(sorted(BUTTON_BINDINGS))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
