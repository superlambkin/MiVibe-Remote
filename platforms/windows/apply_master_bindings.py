"""POC_027A 用: リモコンの割り当てものでユーザー設定を書き換える（実機 E2E 用）。

- right → click(1696,975) : Claudian のクイックリプライ ✓（OK を送信）
- left  → click(1717,975) : クイックリプライ ✗（NG を送信）
- up    → click(1890,470) : 前のメッセージ
- down  → click(1890,542) : 次のメッセージ
- power → Obsidian を起動（obsidian:// URI）
- mic   → 無効（ATVV の 0x08/0x00 で録音セッションは開始する。右Alt ホットキー不发）
- menu  → Ctrl+,（Obsidian 設定）
- ok    → Ctrl+Enter（送信）
- back  → Backspace
- tv / home → 無効（未割当）
- volume_up / volume_down → ネイティブ音量（据え置き）
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, r"D:/AI-Agent/MiVibeRemote/platforms/windows/source")

from bridges.xiaomi import xiaomi_config as xc  # noqa: E402

path = Path(os.environ["APPDATA"]) / "MiVibeRemote" / "xiaomi_keys.json"
config = json.loads(path.read_text(encoding="utf-8"))
bindings = config.setdefault("button_bindings", {})


def click(x: int, y: int, label: str) -> list[dict]:
    return [{"type": "click", "x": x, "y": y, "button": "left", "label": label}]


bindings["right"] = click(1696, 975, "点击 OK (1696, 975)")
bindings["left"] = click(1717, 975, "点击 NG (1717, 975)")
bindings["up"] = click(1890, 470, "点击 上一条 (1890, 470)")
bindings["down"] = click(1890, 542, "点击 下一条 (1890, 542)")
bindings["power"] = [
    {
        "type": "command",
        "args": [
            "powershell.exe",
            "-NoProfile",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-Command",
            "Start-Process 'obsidian://'",
        ],
        "label": "打开 Obsidian",
    }
]
bindings["mic"] = []
bindings["menu"] = [{"type": "hotkey", "keys": ["ctrl", "comma"], "label": "Obsidian 设置"}]
bindings["ok"] = [{"type": "hotkey", "keys": ["ctrl", "enter"], "label": "发送"}]
bindings["back"] = [{"type": "hotkey", "keys": ["backspace"], "hold_ms": 20}]
bindings["tv"] = []
bindings["home"] = []

config["mapping_schema_version"] = xc.MAPPING_SCHEMA_VERSION
path.write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
print("written:", path)
print(json.dumps({k: bindings[k] for k in ("right", "left", "up", "down", "mic", "power")}, ensure_ascii=False, indent=2))
