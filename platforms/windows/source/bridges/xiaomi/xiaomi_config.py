#!/usr/bin/env python3
"""Shared per-user configuration for the Xiaomi remote bridge.

Button mappings are stored as a list of action dictionaries.  The supported
action shapes are::

    {"type": "hotkey", "keys": ["ctrl", "c"]}
    {"type": "key", "key": "enter"}
    {"type": "text", "text": "hello"}
    {"type": "command", "args": ["notepad.exe"], "label": "记事本"}
    {"type": "preset_cycle", "label": "循环切换预设"}
    {"type": "mouse_wheel", "delta": 120, "label": "鼠标滚轮上"}
    {"type": "click", "x": 1696, "y": 975, "button": "left", "label": "点击 (1696, 975)"}

``click`` moves the pointer to the absolute screen coordinate and sends one
left (or right) mouse button press/release pair, so it can press on-screen
buttons such as the chat quick replies.
"""

from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import re
import threading
import time

from .voice_asr import DEFAULT_ASR_LANGUAGE, DEFAULT_ASR_TIMEOUT, DEFAULT_ASR_URL


APPDATA = Path(os.environ.get("APPDATA", str(Path.home()))) / os.environ.get(
    "REMOTE_BRIDGE_XIAOMI_APP_ID", "MiVibeRemote"
)
CONFIG_PATH = APPDATA / "xiaomi.json"
KEYS_CONFIG_PATH = APPDATA / "xiaomi_keys.json"

APP_VERSION = "0.7.34"
APP_VERSION = os.environ.get("REMOTE_BRIDGE_XIAOMI_VERSION", APP_VERSION)
MAPPING_SCHEMA_VERSION = 3

YOUTUBE_VOICE_HOTKEY = ("ctrl", "shift", "y")
YOUTUBE_VOICE_TRIGGER_MODE = "hold"
MUSIC_VOICE_HOTKEY = ("rightalt",)
MUSIC_VOICE_TRIGGER_MODE = "hold"
IE_VOICE_HOTKEY = ("ctrl", "shift", "e")
IE_VOICE_TRIGGER_MODE = "toggle"
OBSIDIAN_VOICE_HOTKEY = ("rightalt",)
OBSIDIAN_VOICE_TRIGGER_MODE = "hold"
DEFAULT_VOICE_HOTKEY = OBSIDIAN_VOICE_HOTKEY
PRESET_ORDER = ("obsidian", "music", "ie")
# The name that the window shows for a profile of the factory.
PRESET_NAMES = {
    "obsidian": "Obsidian",
    "music": "Music",
    "ie": "IE",
}
# The applications that carry a profile of the factory.
DEFAULT_PRESET_PROCESS_MAP = {
    "Obsidian.exe": "obsidian",
    "SodaMusic.exe": "music",
}
SIDED_MODIFIER_KEYS = frozenset(
    {
        "leftctrl",
        "rightctrl",
        "leftshift",
        "rightshift",
        "leftalt",
        "rightalt",
    }
)

HOTKEY_VK = {
    "backspace": 0x08,
    "tab": 0x09,
    "enter": 0x0D,
    "shift": 0x10,
    "ctrl": 0x11,
    "alt": 0x12,
    "pause": 0x13,
    "capslock": 0x14,
    "esc": 0x1B,
    "space": 0x20,
    "pageup": 0x21,
    "pagedown": 0x22,
    "end": 0x23,
    "home": 0x24,
    "left": 0x25,
    "up": 0x26,
    "right": 0x27,
    "down": 0x28,
    "printscreen": 0x2C,
    "insert": 0x2D,
    "delete": 0x2E,
    "win": 0x5B,
    "leftwin": 0x5B,
    "rightwin": 0x5C,
    "apps": 0x5D,
    "num0": 0x60,
    "num1": 0x61,
    "num2": 0x62,
    "num3": 0x63,
    "num4": 0x64,
    "num5": 0x65,
    "num6": 0x66,
    "num7": 0x67,
    "num8": 0x68,
    "num9": 0x69,
    "multiply": 0x6A,
    "add": 0x6B,
    "subtract": 0x6D,
    "decimal": 0x6E,
    "divide": 0x6F,
    "leftshift": 0xA0,
    "rightshift": 0xA1,
    "leftctrl": 0xA2,
    "rightctrl": 0xA3,
    "leftalt": 0xA4,
    "rightalt": 0xA5,
    "volume_mute": 0xAD,
    "volume_down": 0xAE,
    "volume_up": 0xAF,
    "media_next": 0xB0,
    "media_prev": 0xB1,
    "media_stop": 0xB2,
    "media_play_pause": 0xB3,
    "minus": 0xBD,
    "-": 0xBD,
    "plus": 0xBB,
    "=": 0xBB,
    ";": 0xBA,
    ",": 0xBC,
    ".": 0xBE,
    "/": 0xBF,
    "`": 0xC0,
    "[": 0xDB,
    "\\": 0xDC,
    "]": 0xDD,
    "'": 0xDE,
}

HOTKEY_ALIASES = {
    "control": "ctrl",
    "left control": "leftctrl",
    "right control": "rightctrl",
    "left ctrl": "leftctrl",
    "right ctrl": "rightctrl",
    "left shift": "leftshift",
    "right shift": "rightshift",
    "left alt": "leftalt",
    "right alt": "rightalt",
    "windows": "win",
    "left win": "leftwin",
    "right win": "rightwin",
    "lwin": "leftwin",
    "rwin": "rightwin",
    "return": "enter",
    "escape": "esc",
    "page up": "pageup",
    "page down": "pagedown",
    "volume up": "volume_up",
    "volume down": "volume_down",
    "volume mute": "volume_mute",
}

DEFAULT_ADDRESS = ""

# Voice-to-text settings. The recorded audio is sent to a MyWhisperServer
# ASR endpoint and the transcript is typed into the focused window.
DEFAULT_VOICE_MIN_HOLD_MS = 1000
DEFAULT_VOICE_RELEASE_DEBOUNCE_MS = 250
# Where the text of a microphone hold comes from.  The bridge can ask the
# local ASR server, it can open the voice typing of Windows (Win+H), or it
# can remember the window that was in front and type the text there ("auto").
VOICE_INPUT_TARGET_ASR = "asr"
VOICE_INPUT_TARGET_AUTO = "auto"
VOICE_INPUT_TARGET_WINDOWS = "windows"
VOICE_INPUT_TARGETS = (
    VOICE_INPUT_TARGET_ASR,
    VOICE_INPUT_TARGET_AUTO,
    VOICE_INPUT_TARGET_WINDOWS,
)
# The voice typing of Windows opens with this chord and with no other one.
VOICE_WINDOWS_HOTKEY = "win+h"
# Where the sound of the voice input comes from.  The remote brings its
# own microphone over the air, or a recording device of Windows is used.
VOICE_AUDIO_SOURCE_REMOTE = "remote"
VOICE_AUDIO_SOURCE_DEVICE = "device"
VOICE_AUDIO_SOURCES = (VOICE_AUDIO_SOURCE_REMOTE, VOICE_AUDIO_SOURCE_DEVICE)

VOICE_CONFIG_DEFAULTS = {
    "text_mode": False,
    "input_target": VOICE_INPUT_TARGET_ASR,
    "asr_url": DEFAULT_ASR_URL,
    "asr_language": DEFAULT_ASR_LANGUAGE,
    "asr_timeout": DEFAULT_ASR_TIMEOUT,
    "min_hold_ms": DEFAULT_VOICE_MIN_HOLD_MS,
    "release_debounce_ms": DEFAULT_VOICE_RELEASE_DEBOUNCE_MS,
    "audio_source": VOICE_AUDIO_SOURCE_REMOTE,
    "audio_device": "",
}

BUTTONS = (
    ("power", "电源键"),
    ("mic", "麦克风键"),
    ("up", "上键"),
    ("left", "左键"),
    ("ok", "确定键"),
    ("right", "右键"),
    ("down", "下键"),
    ("back", "返回键"),
    ("volume_up", "音量 +"),
    ("home", "主页键"),
    ("volume_down", "音量 -"),
    ("menu", "菜单键"),
    ("tv", "TV 键"),
)

BUTTON_ALIASES = {
    "up": ["kbd:VK_26:SC_048:E0:down", "kbd:VK_26:SC_048:N:down"],
    "down": ["kbd:VK_28:SC_050:E0:down", "kbd:VK_28:SC_050:N:down"],
    "left": ["kbd:VK_25:SC_04B:E0:down", "kbd:VK_25:SC_04B:N:down"],
    "right": ["kbd:VK_27:SC_04D:E0:down", "kbd:VK_27:SC_04D:N:down"],
    "ok": ["kbd:VK_0D:SC_01C:N:down"],
    "back": ["kbd:VK_A6:SC_000:E0:down", "kbd:VK_08:SC_00E:N:down"],
    "home": ["kbd:VK_AC:SC_000:E0:down", "kbd:VK_24:SC_047:E0:down"],
    "menu": [
        "kbd:VK_5D:SC_05D:E0:down",
        "kbd:VK_5D:SC_05D:N:down",
        "kbd:VK_5D:SC_000:E0:down",
    ],
    "tv": [
        "kbd:VK_C0:SC_029:N:down",
        "kbd:VK_C0:SC_029:E0:down",
    ],
    "power": ["kbd:VK_FF:SC_05E:E0:down"],
    "volume_up": [
        "kbd:VK_AF:SC_000:E0:down",
        "kbd:VK_AF:SC_000:N:down",
    ],
    "volume_down": [
        "kbd:VK_AE:SC_000:E0:down",
        "kbd:VK_AE:SC_000:N:down",
    ],
    "mic": [],
}


# The click coordinates below were measured on a 1920x1200 display with
# Obsidian maximized.  They are environment dependent; the settings window can
# capture a fresh position with "当前鼠标位置设为点击".
DEFAULT_BUTTON_BINDINGS = {
    "power": [{"type": "hotkey", "keys": ["esc"]}],
    "mic": [{"type": "hotkey", "keys": list(DEFAULT_VOICE_HOTKEY)}],
    "up": [{"type": "click", "x": 1890, "y": 470, "button": "left", "label": "点击 (1890, 470)"}],
    "left": [{"type": "click", "x": 1717, "y": 975, "button": "left", "label": "点击 (1717, 975)"}],
    "ok": [{"type": "hotkey", "keys": ["enter"]}],
    "right": [{"type": "click", "x": 1696, "y": 975, "button": "left", "label": "点击 (1696, 975)"}],
    "down": [{"type": "click", "x": 1890, "y": 542, "button": "left", "label": "点击 (1890, 542)"}],
    "back": [{"type": "hotkey", "keys": ["backspace"], "hold_ms": 20}],
    "volume_up": [{"type": "hotkey", "keys": ["volume_up"]}],
    "home": [{"type": "hotkey", "keys": ["leftwin", "d"]}],
    "volume_down": [{"type": "hotkey", "keys": ["volume_down"]}],
    "menu": [{"type": "hotkey", "keys": ["shift", "f10"]}],
    "tv": [{"type": "hotkey", "keys": ["alt", "esc"]}],
}

# YouTube はブラウザでiemann。既是のブラウザで開く。
YOUTUBE_START_COMMAND = "Start-Process 'https://www.youtube.com'"

# Internet Explorer。退休で見えないこともあるので、场所で探す。
IE_START_COMMAND = (
    "$paths = @("
    "(Join-Path $env:ProgramFiles 'Internet Explorer\\iexplore.exe'), "
    "(Join-Path ${env:ProgramFiles(x86)} 'Internet Explorer\\iexplore.exe')"
    ") | Where-Object { $_ -and (Test-Path $_) }; "
    "$exe = $paths | Select-Object -First 1; "
    "if ($exe) { Start-Process $exe } else { Start-Process 'iexplore.exe' }"
)


MUSIC_START_COMMAND = (
    "$paths = @("
    "(Join-Path $env:LOCALAPPDATA 'Programs\\Soda Music\\SodaMusicLauncher.exe'), "
    "(Join-Path $env:LOCALAPPDATA 'Programs\\Soda Music\\SodaMusic.exe'), "
    "(Join-Path $env:ProgramFiles 'Soda Music\\SodaMusicLauncher.exe')"
    ") | Where-Object { $_ -and (Test-Path $_) }; "
    "$exe = $paths | Select-Object -First 1; "
    "if ($exe) { Start-Process $exe } else { Start-Process 'SodaMusic.exe' }"
)


OBSIDIAN_START_COMMAND = (
    "$app = Get-StartApps | Where-Object { $_.Name -match 'Obsidian' } "
    "| Select-Object -First 1; "
    "if ($app) { Start-Process ('shell:AppsFolder\\' + $app.AppID) } "
    "else { $paths = @("
    "(Join-Path $env:LOCALAPPDATA 'Obsidian\\Obsidian.exe'), "
    "(Join-Path $env:ProgramFiles 'Obsidian\\Obsidian.exe')"
    ") | Where-Object { $_ -and (Test-Path $_) }; "
    "$exe = $paths | Select-Object -First 1; "
    "if ($exe) { Start-Process $exe } else { Start-Process 'Obsidian.exe' } }"
)


def _browser_button_bindings() -> dict:
    """The buttons of a browser.

    The pages are moved with the page keys, and the way back is alt and
    the left arrow.  The video is played with the volume keys.
    """

    bindings = copy.deepcopy(DEFAULT_BUTTON_BINDINGS)
    bindings["up"] = [{"type": "hotkey", "keys": ["pageup"]}]
    bindings["down"] = [{"type": "hotkey", "keys": ["pagedown"]}]
    bindings["left"] = [{"type": "hotkey", "keys": ["alt", "left"]}]
    bindings["right"] = [{"type": "hotkey", "keys": ["alt", "right"]}]
    bindings["back"] = [{"type": "hotkey", "keys": ["alt", "left"]}]
    bindings["home"] = [{"type": "hotkey", "keys": ["ctrl", "home"]}]
    bindings["menu"] = [{"type": "hotkey", "keys": ["esc"]}]
    bindings["tv"] = [{"type": "hotkey", "keys": ["f11"]}]
    return bindings


def youtube_button_bindings() -> dict:
    bindings = _browser_button_bindings()
    bindings["mic"] = [
        {"type": "hotkey", "keys": list(YOUTUBE_VOICE_HOTKEY)}
    ]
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
                YOUTUBE_START_COMMAND,
            ],
            "label": "打开 YouTube",
        }
    ]
    # 视频は_media Allocで brighter。
    bindings["volume_up"] = [{"type": "hotkey", "keys": ["volume_up"]}]
    bindings["volume_down"] = [{"type": "hotkey", "keys": ["volume_down"]}]
    return bindings


def ie_button_bindings() -> dict:
    bindings = _browser_button_bindings()
    bindings["mic"] = [
        {"type": "hotkey", "keys": list(IE_VOICE_HOTKEY)}
    ]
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
                IE_START_COMMAND,
            ],
            "label": "打开 IE",
        }
    ]
    return bindings


def music_button_bindings() -> dict:
    return {
        "power": [
            {
                "type": "command",
                "args": [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-WindowStyle",
                    "Hidden",
                    "-Command",
                    MUSIC_START_COMMAND,
                ],
                "label": "Music",
            }
        ],
        "mic": [],
        "up": [{"type": "hotkey", "keys": ["left"], "label": "Left"}],
        "left": [{"type": "hotkey", "keys": ["leftctrl", "left"], "label": "Left Ctrl + Left"}],
        "ok": [{"type": "hotkey", "keys": ["space"], "label": "Space"}],
        "right": [{"type": "hotkey", "keys": ["leftctrl", "right"], "label": "Left Ctrl + Right"}],
        "down": [{"type": "hotkey", "keys": ["right"], "label": "Right"}],
        "back": [],
        "volume_up": [{"type": "hotkey", "keys": ["volume_up"], "label": "Volume +"}],
        "home": [{"type": "hotkey", "keys": ["ctrl", "home"]}],
        "volume_down": [{"type": "hotkey", "keys": ["volume_down"], "label": "Volume -"}],
        "menu": [],
        "tv": [{"type": "preset_cycle", "label": "プリセット切替"}],
    }


def obsidian_button_bindings() -> dict:
    return {
        "power": [
            {
                "type": "command",
                "args": [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-WindowStyle",
                    "Hidden",
                    "-Command",
                    OBSIDIAN_START_COMMAND,
                ],
                "label": "Obsidian",
            }
        ],
        "mic": [{"type": "hotkey", "keys": list(OBSIDIAN_VOICE_HOTKEY), "label": "音声入力"}],
        "up": [{"type": "click", "x": 2835, "y": 700, "button": "left", "label": "(2835, 700)"}],
        "left": [{"type": "click", "x": 2520, "y": 1460, "button": "left", "label": "(2520, 1460)"}],
        "ok": [{"type": "hotkey", "keys": ["leftctrl", "enter"], "label": "Left Ctrl + Enter"}],
        "right": [{"type": "click", "x": 2490, "y": 1460, "button": "left", "label": "(2490, 1460)"}],
        "down": [{"type": "click", "x": 2835, "y": 880, "button": "left", "label": "(2835, 880)"}],
        "back": [{"type": "hotkey", "keys": ["tab"], "label": "Tab"}],
        "volume_up": [{"type": "hotkey", "keys": ["volume_up"], "label": "Volume +"}],
        "home": [{"type": "hotkey", "keys": ["ctrl", "home"]}],
        "volume_down": [{"type": "hotkey", "keys": ["volume_down"], "label": "Volume -"}],
        "menu": [{"type": "glass_live_toggle", "mode": "start", "label": "AIグラス Live 通話"}],
        "tv": [{"type": "preset_cycle", "label": "プリセット切替"}],
    }


def preset_button_bindings(preset: str) -> dict:
    if preset == "obsidian":
        return obsidian_button_bindings()
    if preset == "music":
        return music_button_bindings()
    if preset == "ie":
        return ie_button_bindings()
    if preset == "youtube":
        return youtube_button_bindings()
    return obsidian_button_bindings()


def preset_process_map(config: dict) -> dict:
    """Return the applications that carry a profile.

    The factory knows Obsidian and Music, and the user can add more.
    The choice of the user wins over the factory.  After deleting all
    presets, ``preset_process_map_cleared`` suppresses the factory map.
    """

    mapping = {} if config.get("preset_process_map_cleared") else dict(DEFAULT_PRESET_PROCESS_MAP)
    stored = config.get("preset_process_map")
    if isinstance(stored, dict):
        for process, profile in stored.items():
            if str(process).strip() and str(profile or "").strip():
                mapping[str(process)] = str(profile)
    return mapping


def hidden_preset_ids(keys_config: dict) -> set[str]:
    """Return factory preset ids that the user deleted."""

    hidden = keys_config.get("hidden_presets", [])
    if not isinstance(hidden, list):
        return set()
    return {str(item).strip() for item in hidden if str(item).strip()}


def custom_preset_definitions(keys_config: dict) -> dict:
    definitions = keys_config.get("custom_presets", {})
    return definitions if isinstance(definitions, dict) else {}


def available_preset_order(keys_config: dict) -> tuple[str, ...]:
    hidden = hidden_preset_ids(keys_config)
    built_in = tuple(preset for preset in PRESET_ORDER if preset not in hidden)
    return built_in + tuple(custom_preset_definitions(keys_config))


def default_profile_bindings(keys_config: dict) -> dict:
    """The bindings that every profile starts from.

    The user can keep the profiles that are in use now as the defaults,
    so a new profile starts from the work of the user and not from the
    factory.
    """

    defaults = {}
    stored = keys_config.get("default_preset_bindings")
    if isinstance(stored, dict):
        for preset, bindings in stored.items():
            if isinstance(bindings, dict):
                defaults[str(preset)] = copy.deepcopy(bindings)
    for preset in PRESET_ORDER:
        if preset not in defaults:
            defaults[preset] = preset_button_bindings(preset)
    return defaults


def save_profiles_as_the_defaults(keys_config: dict) -> dict:
    """Keep the profiles that are in use now as the defaults.

    The profile that is in use and the ones that are saved are kept, so
    a new profile starts from them.
    """

    profiles = keys_config.get("preset_bindings")
    if not isinstance(profiles, dict):
        profiles = {}
    kept: dict[str, dict] = {}
    for preset, bindings in profiles.items():
        if isinstance(bindings, dict) and bindings:
            kept[str(preset)] = copy.deepcopy(bindings)
    for preset in PRESET_ORDER:
        if preset not in kept:
            kept[preset] = preset_button_bindings(preset)
    keys_config["default_preset_bindings"] = kept
    return kept


def saved_preset_button_bindings(keys_config: dict, preset: str) -> dict:
    """Return an independent saved profile, falling back to its default."""

    profiles = keys_config.get("preset_bindings", {})
    if isinstance(profiles, dict):
        saved = profiles.get(preset)
        if isinstance(saved, dict) and saved:
            return copy.deepcopy(saved)
    defaults = default_profile_bindings(keys_config)
    if preset in defaults:
        return copy.deepcopy(defaults[preset])
    return preset_button_bindings(preset)


def save_preset_button_bindings(
    keys_config: dict, preset: str, bindings: dict
) -> None:
    """Persist one preset without replacing mappings saved for other presets."""

    profiles = keys_config.setdefault("preset_bindings", {})
    if not isinstance(profiles, dict):
        profiles = {}
        keys_config["preset_bindings"] = profiles
    profiles[preset] = copy.deepcopy(bindings)


def next_preset(
    preset: str, order: tuple[str, ...] = PRESET_ORDER
) -> str:
    if not order:
        return ""
    try:
        index = order.index(preset)
    except ValueError:
        return order[0]
    return order[(index + 1) % len(order)]


def apply_preset_configuration(
    config: dict,
    keys_config: dict,
    preset: str,
    preserve_cycle_actions: bool = True,
) -> str:
    preset_order = available_preset_order(keys_config)
    if not preset_order:
        config["active_preset"] = ""
        return ""
    if preset not in preset_order:
        preset = preset_order[0]
    current_preset = str(config.get("active_preset", preset_order[0]))
    current_bindings = keys_config.get("button_bindings", {})
    if current_preset in preset_order and isinstance(current_bindings, dict):
        save_preset_button_bindings(
            keys_config, current_preset, current_bindings
        )
        current_custom = custom_preset_definitions(keys_config).get(current_preset)
        if isinstance(current_custom, dict):
            current_custom["voice_hotkey"] = str(config.get("voice_hotkey", ""))
            current_custom["voice_trigger_mode"] = str(
                config.get("voice_trigger_mode", "hold")
            )
            current_custom["voice_shortcut_enabled"] = bool(
                config.get("voice_shortcut_enabled", True)
            )
    cycle_bindings = {}
    if preserve_cycle_actions and isinstance(current_bindings, dict):
        for button, actions in current_bindings.items():
            action_list = actions if isinstance(actions, list) else [actions]
            if any(
                isinstance(action, dict) and action.get("type") == "preset_cycle"
                for action in action_list
            ):
                cycle_bindings[button] = copy.deepcopy(actions)

    bindings = saved_preset_button_bindings(keys_config, preset)
    bindings.update(cycle_bindings)
    voice_profiles = {
        "obsidian": (OBSIDIAN_VOICE_HOTKEY, OBSIDIAN_VOICE_TRIGGER_MODE),
        "music": (MUSIC_VOICE_HOTKEY, MUSIC_VOICE_TRIGGER_MODE),
        "ie": (IE_VOICE_HOTKEY, IE_VOICE_TRIGGER_MODE),
        "youtube": (YOUTUBE_VOICE_HOTKEY, YOUTUBE_VOICE_TRIGGER_MODE),
    }
    custom_preset = custom_preset_definitions(keys_config).get(preset)
    if isinstance(custom_preset, dict):
        voice_hotkey = tuple(
            hotkey_tokens(custom_preset.get("voice_hotkey", ""))
        ) or DEFAULT_VOICE_HOTKEY
        voice_trigger_mode = str(
            custom_preset.get("voice_trigger_mode", "hold")
        )
        voice_shortcut_enabled = bool(
            custom_preset.get("voice_shortcut_enabled", True)
        )
    else:
        voice_hotkey, voice_trigger_mode = voice_profiles[preset]
        voice_shortcut_enabled = True
    config["active_preset"] = preset
    config["voice_shortcut_enabled"] = voice_shortcut_enabled
    config["voice_hotkey"] = "+".join(voice_hotkey)
    config["voice_trigger_mode"] = voice_trigger_mode
    keys_config["button_bindings"] = copy.deepcopy(bindings)
    save_preset_button_bindings(keys_config, preset, bindings)
    return preset


def cycle_preset_configuration(config: dict, keys_config: dict) -> str:
    order = available_preset_order(keys_config)
    if not order:
        config["active_preset"] = ""
        return ""
    return apply_preset_configuration(
        config,
        keys_config,
        next_preset(
            str(config.get("active_preset", order[0])), order
        ),
    )


def default_voice_config() -> dict:
    """Return a fresh copy of the voice-to-text settings."""

    return dict(VOICE_CONFIG_DEFAULTS)


def voice_input_target(value: object) -> str:
    """Return the voice input target, whatever the user wrote.

    The voice typing of Windows is written in several ways, and all of
    them mean the same target.  The auto target keeps the window that
    was in front when the microphone was pressed.
    """

    text = str(value or "").strip().casefold()
    if text in {"windows", "win", "win_h", "win+h", "voice_typing", "win_voice"}:
        return VOICE_INPUT_TARGET_WINDOWS
    if text == VOICE_INPUT_TARGET_AUTO:
        return VOICE_INPUT_TARGET_AUTO
    return VOICE_INPUT_TARGET_ASR


def voice_audio_source(value: object) -> str:
    """Return the source of the sound of the voice input.

    The remote brings its own microphone, or a recording device of
    Windows is used.  Anything that is not known falls back to the
    microphone of the remote, so a typo does not change the sound.
    """

    text = str(value or "").strip().casefold()
    if text in {VOICE_AUDIO_SOURCE_DEVICE, "windows_device", "device"}:
        return VOICE_AUDIO_SOURCE_DEVICE
    return VOICE_AUDIO_SOURCE_REMOTE


def voice_settings(config: dict) -> dict:
    """Return the normalized voice section, filling in every missing key."""

    section = config.get("voice") if isinstance(config, dict) else None
    if not isinstance(section, dict):
        section = {}
    settings = dict(VOICE_CONFIG_DEFAULTS)
    for key in VOICE_CONFIG_DEFAULTS:
        if key in section:
            settings[key] = section[key]
    settings["text_mode"] = bool(settings["text_mode"])
    settings["input_target"] = voice_input_target(settings.get("input_target"))
    settings["audio_source"] = voice_audio_source(settings.get("audio_source"))
    settings["audio_device"] = str(settings.get("audio_device") or "").strip()
    settings["asr_url"] = str(settings["asr_url"]).strip() or DEFAULT_ASR_URL
    settings["asr_language"] = (
        str(settings["asr_language"]).strip() or DEFAULT_ASR_LANGUAGE
    )
    try:
        settings["asr_timeout"] = float(settings["asr_timeout"])
    except (TypeError, ValueError):
        settings["asr_timeout"] = DEFAULT_ASR_TIMEOUT
    settings["asr_timeout"] = max(1.0, settings["asr_timeout"])
    for key in ("min_hold_ms", "release_debounce_ms"):
        try:
            value = int(settings[key])
        except (TypeError, ValueError):
            value = VOICE_CONFIG_DEFAULTS[key]
        settings[key] = max(0, value)
    return settings


def build_open_app_action(path: str) -> dict:
    """Build the action that launches an application file.

    The binding editor offers this for buttons such as the power key, so a
    single remote button can start Obsidian directly.

    Raises:
        ValueError: when the path cannot be used to launch a program.
    """

    cleaned = str(path or "").strip()
    if not cleaned:
        raise ValueError("请选择要打开的程序")
    if '"' in cleaned or ";" in cleaned:
        raise ValueError("程序路径包含非法字符")
    if not cleaned.lower().endswith(".exe"):
        raise ValueError("只能启动 .exe 程序")
    folder = str(Path(cleaned).parent) if Path(cleaned).is_absolute() else ""
    return {
        "type": "command",
        "args": [cleaned],
        "cwd": folder,
        "label": Path(cleaned).name,
    }


def apply_voice_text_settings(config: dict, values: dict) -> dict:
    """Write the text injection settings coming from the settings UI.

    The UI collects the values as strings, so this helper normalises them
    and rejects anything that would break the ASR call at runtime.  Values
    that are not present keep the stored setting.

    Raises:
        ValueError: when a value cannot be used.
    """

    voice = dict(config.get("voice") or {})
    defaults = VOICE_CONFIG_DEFAULTS

    def _pick(key: str):
        if key in values and values[key] is not None:
            return values[key]
        return voice.get(key, defaults[key])

    asr_url = str(_pick("asr_url")).strip()
    if not asr_url.startswith("http://") and not asr_url.startswith("https://"):
        raise ValueError("ASR 地址必须以 http:// 或 https:// 开头")

    asr_language = str(_pick("asr_language")).strip()
    if not asr_language:
        raise ValueError("识别语言不能为空")

    try:
        asr_timeout = float(_pick("asr_timeout"))
    except (TypeError, ValueError):
        raise ValueError("ASR 超时必须是数字") from None
    if asr_timeout <= 0:
        raise ValueError("ASR 超时必须大于 0")

    try:
        min_hold_ms = int(_pick("min_hold_ms"))
    except (TypeError, ValueError):
        raise ValueError("最短保持必须是整数毫秒") from None
    if min_hold_ms < 0:
        raise ValueError("最短保持不能为负数")

    try:
        release_debounce_ms = int(_pick("release_debounce_ms"))
    except (TypeError, ValueError):
        raise ValueError("释放防抖必须是整数毫秒") from None
    if release_debounce_ms < 0:
        raise ValueError("释放防抖不能为负数")

    voice.update(
        {
            "text_mode": bool(_pick("text_mode")),
            "input_target": voice_input_target(_pick("input_target")),
            "asr_url": asr_url,
            "asr_language": asr_language,
            "asr_timeout": asr_timeout,
            "min_hold_ms": min_hold_ms,
            "release_debounce_ms": release_debounce_ms,
            "audio_source": voice_audio_source(_pick("audio_source")),
            "audio_device": str(_pick("audio_device") or "").strip(),
        }
    )
    config["voice"] = voice
    return config


def preset_switch_setting(config: dict, preset: str) -> dict:
    """Return the switch setting of one preset.

    Every preset has its own switch key setting: the preset that the
    switch key activates and whether the application is started after
    it.  A preset without its own setting follows the one of the whole
    configuration.
    """

    preset_id = str(preset or "").strip()
    targets = config.get("switch_targets")
    entry = None
    if isinstance(targets, dict) and preset_id:
        candidate = targets.get(preset_id)
        if isinstance(candidate, dict):
            entry = candidate
    if entry is None:
        return {
            "preset": preset_id,
            "target": str(config.get("switch_target") or ""),
            "launch": bool(config.get("switch_launch", False)),
        }
    return {
        "preset": preset_id,
        "target": str(entry.get("target") or ""),
        "launch": bool(entry.get("launch", False)),
    }


def apply_preset_switch_setting(
    config: dict, preset: str, target: str, launch: bool
) -> dict:
    """Store the switch setting of one preset and keep the others."""

    preset_id = str(preset or "").strip()
    if not preset_id:
        raise ValueError("the preset is missing")
    targets = config.get("switch_targets")
    if not isinstance(targets, dict):
        targets = {}
    else:
        targets = dict(targets)
    entry = targets.get(preset_id)
    entry = dict(entry) if isinstance(entry, dict) else {}
    entry["target"] = str(target or "").strip()
    entry["launch"] = bool(launch)
    targets[preset_id] = entry
    config["switch_targets"] = targets
    return config


def default_config() -> dict:
    return {
        "version": APP_VERSION,
        "address": DEFAULT_ADDRESS,
        "gain_db": 10.0,
        "retry_delay": 3.0,
        "voice_shortcut_enabled": True,
        "voice_hotkey": "+".join(DEFAULT_VOICE_HOTKEY),
        "voice_trigger_mode": OBSIDIAN_VOICE_TRIGGER_MODE,
        "voice": default_voice_config(),
        "active_preset": "obsidian",
        # The profile the application loads at the start.  It is a setting
        # of its own, so it stays the same when the profile in use changes.
        # Empty means the profile that was in use the last time, so the
        # user does not lose the profile they were working in.
        "startup_profile": "",
        "switch_targets": {},
        # The profile of the application in front, without asking.
        "preset_follow_foreground": False,
        "preset_process_map": {},
        "raw_mapping_enabled": True,
        # How often the state of the glasses is asked, in minutes.  The
        # glasses are left alone long enough to sleep, and the user can
        # ask for a new answer with a click.
        "glasses_refresh_minutes": 1,
        "tv_action_ready_delay": 2.0,
        "special_key_hook_enabled": True,
        "hid_report_tap_enabled": True,
        "hid_tap_compatible": False,
        "back_repeat_delay": 0.28,
        "back_repeat_interval": 0.04,
        "volume_repeat_delay": 0.40,
        "volume_repeat_interval": 0.12,
    }


def default_keys_config() -> dict:
    return {
        "profile_name": "Xiaomi remote isolated mapping",
        "mapping_schema_version": MAPPING_SCHEMA_VERSION,
        "device_match": [],
        "allow_all_devices_for_actions": False,
        "listen_keyboard": True,
        "listen_mouse": False,
        "listen_consumer": True,
        "dedupe_hid_reports": True,
        "learn_log": "xiaomi-keys/learn_events.jsonl",
        "action_log": "xiaomi-keys/action_events.jsonl",
        "handle_key_up": False,
        "handle_mouse_move": False,
        "button_aliases": copy.deepcopy(BUTTON_ALIASES),
        "button_bindings": obsidian_button_bindings(),
        "preset_bindings": {
            preset: preset_button_bindings(preset) for preset in PRESET_ORDER
        },
        "custom_presets": {},
        "bindings": {},
    }


def _backup_path(path: Path) -> Path:
    return path.with_name(f"{path.name}.backup")


def _lock_path(path: Path) -> Path:
    return path.with_name(f"{path.name}.lock")


# The window and the bridge worker are separate processes that save the same
# files.  On Windows a replace fails while the other process still holds the
# old file, so the writers take a lock file first.
_WRITE_LOCK = threading.RLock()
_LOCK_STATE = threading.local()


def _lock_bytes(handle) -> None:
    """Lock the first byte of a file for the other processes."""

    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        return
    import fcntl

    fcntl.flock(handle.fileno(), fcntl.LOCK_EX)


def _unlock_bytes(handle) -> None:
    """Release the lock taken by :func:`_lock_bytes`."""

    if os.name == "nt":
        import msvcrt

        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        return
    import fcntl

    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
    except OSError:
        pass


class _FileLock:
    """Serialise the writers of one configuration file.

    The lock is re-entrant inside one thread, so a recovery that writes
    while it holds the lock does not wait for itself.
    """

    def __init__(self, path: Path) -> None:
        self._path = _lock_path(path)
        self._handle = None

    def __enter__(self) -> "_FileLock":
        _WRITE_LOCK.acquire()
        depth = int(getattr(_LOCK_STATE, "depth", 0))
        _LOCK_STATE.depth = depth + 1
        if depth:
            return self
        try:
            handle = self._path.open("a+b")
            handle.seek(0, os.SEEK_END)
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            _lock_bytes(handle)
            self._handle = handle
        except OSError:
            # A lock that cannot be taken must not stop the save.
            if self._handle is not None:
                try:
                    self._handle.close()
                except OSError:
                    pass
                self._handle = None
        return self

    def __exit__(self, *_exception) -> bool:
        try:
            if self._handle is not None:
                handle = self._handle
                self._handle = None
                try:
                    _unlock_bytes(handle)
                finally:
                    handle.close()
            _LOCK_STATE.depth = max(0, int(getattr(_LOCK_STATE, "depth", 1)) - 1)
        finally:
            _WRITE_LOCK.release()
        return False


def _replace_file(temporary: Path, target: Path, attempts: int = 8) -> None:
    """Replace a file, retrying while Windows still holds the old one.

    Another process that reads the file keeps it open for a moment, and a
    replace during that moment fails with ``WinError 5``.  The retry turns
    that short race into a wait instead of a crash.
    """

    delay = 0.05
    for attempt in range(attempts):
        try:
            os.replace(temporary, target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay)
            delay = min(delay * 1.6, 0.4)


def _read_text(path: Path, attempts: int = 8) -> str:
    """Read a text file, waiting while a replace holds it.

    Windows refuses to open a file that another process replaces at that
    moment.  The wait turns that short moment into a short pause instead
    of an empty configuration.
    """

    delay = 0.02
    for attempt in range(attempts):
        try:
            return path.read_text(encoding="utf-8-sig")
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(delay)
            delay = min(delay * 1.6, 0.2)
    return ""


def _read_json(path: Path) -> dict:
    """Read a configuration file and survive a broken one.

    A configuration that cannot be parsed is recovered from the backup that
    every save keeps.  When that fails as well the broken file is moved
    aside, so the application starts with the defaults instead of
    refusing to run.

    The read takes the same lock as a write.  Windows refuses a replace
    while another process holds the file open, so a reader that does not
    lock makes the writer fail.
    """

    with _FileLock(path):
        try:
            raw = _read_text(path)
        except OSError:
            return {}
        if not raw.strip():
            # An empty file is as broken as a damaged one, so the backup of
            # the last save is used here as well.
            return _recover_from_backup(path)
        try:
            parsed = json.loads(raw)
        except (UnicodeDecodeError, json.JSONDecodeError):
            return _recover_from_backup(path)
        return parsed if isinstance(parsed, dict) else {}


def _recover_from_backup(path: Path) -> dict:
    """Restore a broken configuration file from its backup."""

    backup = _backup_path(path)
    recovered: dict = {}
    try:
        raw = _read_text(backup)
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            recovered = parsed
    except (OSError, UnicodeError, json.JSONDecodeError):
        recovered = {}

    if recovered:
        try:
            _write_json(path, recovered)
            print(
                f"the configuration was unreadable and was restored from {backup}",
                flush=True,
            )
            return recovered
        except OSError:
            pass

    try:
        broken = path.with_name(f"{path.name}.broken")
        os.replace(path, broken)
        print(f"the configuration was unreadable and was moved to {broken}", flush=True)
    except OSError:
        pass
    return {}


def _write_json(path: Path, data: dict) -> None:
    """Store a configuration file atomically.

    The file is written to a temporary name and then replaced, so a reader
    never sees a half written file.  The replace runs under a lock file,
    because the window and the bridge worker save the same file.
    """

    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    with _FileLock(path):
        temporary = path.with_name(
            f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp"
        )
        try:
            with temporary.open("w", encoding="utf-8") as stream:
                stream.write(payload)
                stream.flush()
                os.fsync(stream.fileno())
            _replace_file(temporary, path)
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass
        # A copy of the last known good state, so a file that is damaged on
        # disk can be restored instead of being lost.
        _write_backup(path, payload)


def _write_backup(path: Path, payload: str) -> None:
    backup = _backup_path(path)
    temporary = backup.with_name(
        f".{backup.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    )
    try:
        with temporary.open("w", encoding="utf-8") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        _replace_file(temporary, backup)
    except OSError:
        pass
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def read_config_file(path: Path) -> dict:
    """Read a stored configuration file and recover a damaged one.

    The window and the bridge worker read the same files, so this reader
    never writes and never raises for a damaged file.
    """

    return _read_json(path)


def write_config_file(path: Path, payload: dict) -> None:
    """Store a configuration file atomically and keep a backup."""

    _write_json(path, payload)


def normalize_hotkey_token(raw: str) -> str:
    value = str(raw).strip().lower()
    return HOTKEY_ALIASES.get(value, value.replace(" ", ""))


def normalize_bluetooth_address(value: str) -> str:
    compact = re.sub(r"[^0-9a-fA-F]", "", str(value))
    if len(compact) != 12:
        raise ValueError(f"蓝牙地址格式无效：{value}")
    compact = compact.upper()
    return ":".join(compact[index : index + 2] for index in range(0, 12, 2))


def device_token_from_address(value: str) -> str:
    return normalize_bluetooth_address(value).replace(":", "").casefold()


def apply_remote_identity(config: dict, keys_config: dict, address: str) -> str:
    normalized = normalize_bluetooth_address(address)
    config["address"] = normalized
    keys_config["device_match"] = [device_token_from_address(normalized)]
    keys_config["allow_all_devices_for_actions"] = False
    return normalized


def hotkey_tokens(value: str | list[str] | tuple[str, ...]) -> list[str]:
    raw_values = value if isinstance(value, (list, tuple)) else str(value).replace("＋", "+").split("+")
    result: list[str] = []
    for raw in raw_values:
        token = normalize_hotkey_token(str(raw))
        if token and token not in result:
            result.append(token)
    return result


def hotkey_injection_method(value: str | list[str] | tuple[str, ...]) -> str:
    """Use scan codes when an app distinguishes the physical modifier side."""
    return (
        "scan_code"
        if any(token in SIDED_MODIFIER_KEYS for token in hotkey_tokens(value))
        else "virtual_key"
    )


def resolve_hotkey_virtual_keys(value: str | list[str] | tuple[str, ...]) -> list[int]:
    result: list[int] = []
    for token in hotkey_tokens(value):
        if token.startswith("vk_"):
            try:
                virtual_key = int(token[3:], 16)
            except ValueError as exc:
                raise ValueError(f"无法识别按键：{token}") from exc
        elif token.startswith("f") and token[1:].isdigit():
            number = int(token[1:])
            virtual_key = 0x6F + number if 1 <= number <= 24 else None
        elif len(token) == 1 and token.isalnum():
            virtual_key = ord(token.upper())
        else:
            virtual_key = HOTKEY_VK.get(token)
        if virtual_key is None:
            raise ValueError(f"无法识别按键：{token}")
        if not 0 <= virtual_key <= 0xFF:
            raise ValueError(f"按键编码超出 Windows 支持范围：{token}")
        if virtual_key not in result:
            result.append(virtual_key)
    if not result:
        raise ValueError("语音快捷键不能为空")
    return result


def voice_hotkey_from_configs(config: dict, keys_config: dict) -> list[str]:
    configured = hotkey_tokens(config.get("voice_hotkey", ""))
    mic_actions = keys_config.get("button_bindings", {}).get("mic", [])
    if isinstance(mic_actions, dict):
        mic_actions = [mic_actions]
    mapped: list[str] = []
    for action in mic_actions if isinstance(mic_actions, list) else []:
        if isinstance(action, dict) and action.get("type") == "hotkey":
            mapped = hotkey_tokens(action.get("keys", []))
            if mapped:
                break

    default = list(DEFAULT_VOICE_HOTKEY)
    if mapped and configured and mapped != configured:
        # Older versions stored this setting twice. Preserve the non-default side
        # during migration; when both sides are custom, the visible button mapping wins.
        if mapped == default and configured != default:
            chosen = configured
        else:
            chosen = mapped
    else:
        chosen = mapped or configured or default
    resolve_hotkey_virtual_keys(chosen)
    return chosen


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Read the configuration.

    Reading never writes.  Several processes read the same file at the same
    time, and a read that wrote would make them fight over it.
    """

    defaults = default_config()
    config = defaults.copy()
    if path.exists():
        loaded = _read_json(path)
        if isinstance(loaded, dict):
            config.update(loaded)
    # These timings were internal defaults rather than user-facing settings.
    # Upgrade only the known slower defaults so an explicitly tuned value is
    # still preserved.
    if config.get("back_repeat_delay") == 0.45:
        config["back_repeat_delay"] = 0.28
    if config.get("back_repeat_interval") in (0.10, 0.045):
        config["back_repeat_interval"] = 0.04
    config = {key: config.get(key, value) for key, value in defaults.items()}
    config["voice"] = voice_settings(config)
    config["version"] = APP_VERSION
    return config


def _clean_stale_temporaries(path: Path) -> None:
    """Remove the temporary files of a write that never finished.

    A crash during a save leaves the temporary file behind.  They are
    useless and they pile up in the settings folder.
    """

    try:
        for leftover in path.parent.glob(f".{path.name}.*.tmp"):
            try:
                leftover.unlink()
            except OSError:
                pass
    except OSError:
        pass


def migrate_config(path: Path = CONFIG_PATH) -> dict:
    """Read the configuration and store the migrated result once.

    The window runs this at startup, so the file is written by one process
    only.  The bridge worker just reads the result.
    """

    config = load_config(path)
    save_config(config, path)
    _clean_stale_temporaries(path)
    return config


def save_config(config: dict, path: Path = CONFIG_PATH) -> None:
    _write_json(path, config)


def load_keys_config(path: Path = KEYS_CONFIG_PATH) -> dict:
    """Read the key mapping.

    Reading never writes, so the window and the bridge worker can read the
    mapping at the same time.
    """

    config = default_keys_config()
    loaded_schema = MAPPING_SCHEMA_VERSION
    if path.exists():
        loaded = _read_json(path)
        if isinstance(loaded, dict):
            loaded_schema = int(loaded.get("mapping_schema_version", 0) or 0)
            config.update(loaded)
    device_match = config.get("device_match", [])
    config["device_match"] = [
        str(token).strip().casefold()
        for token in device_match
        if str(token).strip()
    ]
    config["allow_all_devices_for_actions"] = False
    config["listen_keyboard"] = True
    config["listen_mouse"] = False
    aliases = config.setdefault("button_aliases", {})
    for key, values in BUTTON_ALIASES.items():
        existing = aliases.get(key, [])
        if isinstance(existing, str):
            existing = [existing]
        elif not isinstance(existing, list):
            existing = []
        aliases[key] = existing + [
            value for value in values if value not in existing
        ]
    bindings = config.setdefault("button_bindings", {})
    if loaded_schema < 1:
        for button_id, actions in DEFAULT_BUTTON_BINDINGS.items():
            bindings.setdefault(button_id, copy.deepcopy(actions))
    profiles = config.get("preset_bindings", {})
    if not isinstance(profiles, dict):
        profiles = {}
    if loaded_schema < 2:
        # Schema 1 had only one global mapping. Treat it as the saved mapping
        # for the active preset; other profiles start from their own defaults.
        active_preset = "obsidian"
        try:
            sibling_config = load_config(path.with_name(CONFIG_PATH.name))
            configured = str(sibling_config.get("active_preset", "obsidian"))
            if configured in PRESET_ORDER:
                active_preset = configured
        except (OSError, ValueError, json.JSONDecodeError):
            pass
        profiles = {
            preset: preset_button_bindings(preset) for preset in PRESET_ORDER
        }
        profiles[active_preset] = copy.deepcopy(bindings)
    else:
        hidden = hidden_preset_ids(config)
        for preset in PRESET_ORDER:
            if preset not in hidden and not isinstance(profiles.get(preset), dict):
                profiles[preset] = preset_button_bindings(preset)
    custom_presets = config.get("custom_presets", {})
    if not isinstance(custom_presets, dict):
        custom_presets = {}
    sanitized_custom_presets = {}
    for preset, details in custom_presets.items():
        if not isinstance(details, dict):
            continue
        preset_id = str(preset).strip()
        name = str(details.get("name", "")).strip()
        if not preset_id or not name:
            continue
        if not isinstance(profiles.get(preset_id), dict):
            # An older schema rebuilt the profiles and lost the custom ones.
            # The profile itself is kept, so it never disappears silently.
            profiles[preset_id] = copy.deepcopy(bindings)
        try:
            voice_hotkey = "+".join(
                hotkey_tokens(details.get("voice_hotkey", ""))
            )
            resolve_hotkey_virtual_keys(voice_hotkey)
        except ValueError:
            voice_hotkey = "+".join(DEFAULT_VOICE_HOTKEY)
        trigger_mode = str(details.get("voice_trigger_mode", "hold"))
        sanitized_custom_presets[preset_id] = {
            "name": name[:20],
            "voice_hotkey": voice_hotkey,
            "voice_trigger_mode": (
                trigger_mode if trigger_mode in {"toggle", "hold"} else "hold"
            ),
            "voice_shortcut_enabled": bool(
                details.get("voice_shortcut_enabled", True)
            ),
        }
    config["custom_presets"] = sanitized_custom_presets
    config["preset_bindings"] = profiles
    back_actions = bindings.get("back", [])
    if isinstance(back_actions, dict):
        back_actions = [back_actions]
    if isinstance(back_actions, list):
        for action in back_actions:
            if not isinstance(action, dict) or "hold_ms" in action:
                continue
            if action.get("type") == "hotkey" and action.get("keys") == [
                "backspace"
            ]:
                action["hold_ms"] = 20
    config["mapping_schema_version"] = MAPPING_SCHEMA_VERSION
    config.setdefault("bindings", {})
    return config


def merge_builtin_presets(config: dict, keys_config: dict) -> bool:
    """Let the profiles of the factory take the place of the ones of the user.

    A profile of the user that carries the name of a profile of the
    factory (Obsidian) is merged into it, so the window shows one profile
    and not two.  The settings of the user win, and the applications that
    used the old profile follow the new one.

    Returns whether something changed.
    """

    definitions = custom_preset_definitions(keys_config)
    if not definitions:
        return False
    profiles = keys_config.get("preset_bindings")
    renamed: dict[str, str] = {}
    for preset_id in list(definitions.keys()):
        details = definitions.get(preset_id)
        if not isinstance(details, dict):
            continue
        name = str(details.get("name") or "").strip().casefold()
        builtin = next(
            (
                preset
                for preset in PRESET_ORDER
                if PRESET_NAMES.get(preset, "").casefold() == name
            ),
            "",
        )
        if not builtin or builtin == preset_id:
            continue
        if isinstance(profiles, dict) and isinstance(profiles.get(preset_id), dict):
            profiles[builtin] = copy.deepcopy(profiles[preset_id])
        if isinstance(profiles, dict):
            profiles.pop(preset_id, None)
        definitions.pop(preset_id, None)
        renamed[preset_id] = builtin
    if not renamed:
        return False
    if isinstance(profiles, dict):
        keys_config["preset_bindings"] = profiles
    mapping = config.get("preset_process_map")
    if isinstance(mapping, dict):
        for process, profile in list(mapping.items()):
            if str(profile) in renamed:
                mapping[process] = renamed[str(profile)]
        config["preset_process_map"] = mapping
    switch_targets = config.get("switch_targets")
    if isinstance(switch_targets, dict):
        updated_targets: dict = {}
        for source_id, entry in switch_targets.items():
            new_source = renamed.get(str(source_id), str(source_id))
            if isinstance(entry, dict):
                new_entry = dict(entry)
                if str(new_entry.get("target") or "") in renamed:
                    new_entry["target"] = renamed[str(new_entry["target"])]
                updated_targets[new_source] = new_entry
            else:
                updated_targets[new_source] = entry
        config["switch_targets"] = updated_targets
    if str(config.get("active_preset") or "") in renamed:
        config["active_preset"] = renamed[str(config["active_preset"])]
    if str(config.get("startup_profile") or "") in renamed:
        config["startup_profile"] = renamed[str(config["startup_profile"])]
    return True


def migrate_keys_config(path: Path = KEYS_CONFIG_PATH) -> dict:
    """Read the key mapping and store the migrated result once."""

    config = load_keys_config(path)
    save_keys_config(config, path)
    _clean_stale_temporaries(path)
    return config


def save_keys_config(config: dict, path: Path = KEYS_CONFIG_PATH) -> None:
    _write_json(path, config)
