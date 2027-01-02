# -*- mode: python ; coding: utf-8 -*-

import os
from pathlib import Path
import sys
from PyInstaller.utils.hooks import collect_all


source = Path(SPECPATH).resolve()
assets = source / "bridges" / "xiaomi" / "assets"

# The bridge of the glasses comes with the program, so the glasses work
# without the other project on the machine.  The path of that project
# is given by the build script.
aiglasses_root = Path(os.environ.get("MIVIBE_AIGLASSES_ROOT", "")).resolve()
if aiglasses_root.is_dir():
    sys.path.insert(0, str(aiglasses_root))
    sys.path.insert(0, str(aiglasses_root / "src"))
frida_gadget = assets / "frida-gadget-17.15.3-windows-x86_64.dll.xz"
app_icon = assets / "MiVibeRemote.ico"
icon_candidates = assets / "icons"
vendor = source.parent / "delivery" / "vendor" / "winsparkle"
winsparkle_dll = vendor / "WinSparkle.dll"
update_config = Path(os.environ.get("MIVIBE_UPDATE_CONFIG_PATH", ""))

if not frida_gadget.is_file():
    raise SystemExit(
        "Missing verified Frida Gadget asset. Run scripts/fetch-third-party.ps1 first."
    )
if not winsparkle_dll.is_file():
    raise SystemExit(
        "Missing verified WinSparkle asset. Run scripts/fetch-third-party.ps1 first."
    )
if not update_config.is_file():
    raise SystemExit("Missing generated online update configuration.")
winrt_datas, winrt_binaries, winrt_hiddenimports = collect_all(
    "winrt", include_py_files=False
)

# The bridge of the glasses decodes the Opus of the glasses with av, so
# av has to be in the package.
#
# The speech recognition itself is NOT in the package: the package is
# kept free of speech recognition code (the check below), and the words
# are recognised by the ASR server (MyWhisperServer) that is already
# there for the voice of the remote.  The voice of the answer falls
# back to SAPI when edge-tts is not there.
av_datas, av_binaries, av_hiddenimports = collect_all(
    "av", include_py_files=False
)
ws_datas, ws_binaries, ws_hiddenimports = collect_all(
    "websockets", include_py_files=False
)
# Bundle aiglasses_native (Rust Win32 WLAN/IP/HTTP helper) so Wi-Fi scans and
# IPv4 lookups run in milliseconds instead of spawning PowerShell loops.
native_datas, native_binaries, native_hiddenimports = collect_all(
    "aiglasses_native", include_py_files=False
)
native_binaries = [b for b in native_binaries if not str(b[0]).lower().endswith(".pdb")]

ui_dist = source.parent / "ui" / "dist"
if not (ui_dist / "index.html").is_file():
    raise SystemExit(
        "Missing the built front end. Run npm run build in platforms/windows/ui."
    )

# The shape of the settings of the glasses, so the window can be drawn
# even when the bridge of the glasses does not answer.
glass_schema = source / "standalone" / "glass_schema.json"

# The Rust tap serves the socket of the Gadget and runs the actions.
rust_tap = source.parent / "rust" / "hid_tap" / "target" / "release" / "mivibe_tap.exe"
rust_tap_datas = []
if rust_tap.is_file():
    rust_tap_datas = [(str(rust_tap), ".")]

datas = [
    (str(frida_gadget), "bridges/xiaomi/assets"),
    # The picture of the application, so the window and the taskbar can
    # have it as well.
    (str(app_icon), "bridges/xiaomi/assets"),
    # The five pictures the user can pick from.
    (str(icon_candidates), "bridges/xiaomi/assets/icons"),
    (str(ui_dist), "ui"),
    (str(glass_schema), "standalone"),
    (str(update_config), "update"),
    *rust_tap_datas,
    *winrt_datas,
]

a = Analysis(
    [str(source / "standalone" / "web_main.py")],
    pathex=[str(source)],
    binaries=[
        (str(winsparkle_dll), "."),
        *winrt_binaries,
        *av_binaries,
        *ws_binaries,
        *native_binaries,
    ],
    datas=[*datas, *av_datas, *ws_datas, *native_datas],
    hiddenimports=[
        "pystray._win32",
        "PIL._tkinter_finder",
        "psutil._pswindows",
        "psutil._psutil_windows",
        "bridges.audio.audio_router",
        "bridges.xiaomi.atvv_live_bridge",
        "bridges.xiaomi.atvv_record",
        "bridges.xiaomi.xiaomi_settings",
        "bridges.xiaomi.hid_report_tap",
        "bridges.xiaomi.hid_tap_runtime",
        "bridges.xiaomi.action_runner",
        "standalone.web_api",
        "standalone.web_server",
        "standalone.mivibe_doctor",
        "standalone.foreground",
        "standalone.autostart",
        "remote_bridge_hub",
        # The bridge of the glasses, so the glasses work without the
        # other project on the machine.
        "bridge_server",
        "aiglasses.protocol.client",
        "aiglasses.protocol.framing",
        "aiglasses.protocol.session",
        "aiglasses.camera.ble_photo",
        "aiglasses.camera.wifi_photo",
        "aiglasses.camera.resize",
        "aiglasses_native",
        "aiglasses.cli",
        "aiglasses.config",
        # The logs are kept small, so this part is needed as well.
        "aiglasses.log_rotation",
        "aiglasses.schema",
        "aiglasses.live",
        "aiglasses.live.audio_io",
        "aiglasses.live.cost_tracker",
        "aiglasses.live.relay",
        "aiglasses.live.server",
        "aiglasses.live.tools",
        "aiglasses.live.wakeup",
        "websockets",
        "webview",
        "bridges.xiaomi.hid_tap_injector",
        "bridges.raw_input_bridge",
        # WinRT projection extensions resolve these two namespaces at runtime.
        # They must be explicit because they are separate wheel distributions,
        # not children shipped by winrt-runtime.
        "winrt.windows.foundation",
        "winrt.windows.foundation.collections",
        "numpy",
        "sounddevice",
        "asyncio",
        "signal",
        "struct",
        *winrt_hiddenimports,
        *av_hiddenimports,
        *ws_hiddenimports,
        *native_hiddenimports,
    ],
    excludes=[
        "bridges.t1",
        "bridges.hanvon",
        "bridges.native_audio",
        "licensing",
        "customer_license",
        "frida",
        # The speech recognition is not in the package.  The bridge of
        # the glasses asks the ASR server (MyWhisperServer) over HTTP
        # instead, so the words are recognised there.  faster_whisper is
        # excluded on purpose: it would drag huggingface_hub in, and the
        # check of the package refuses speech-recognition code.
        "faster_whisper",
        "ctranslate2",
        "onnxruntime",
        "huggingface_hub",
        # The voice of the answer is made by SAPI (System.Speech) when
        # edge-tts is not there, so edge-tts is not needed in the
        # package either.
        "edge_tts",
    ],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="MiVibeRemote",
    console=False,
    debug=False,
    strip=False,
    upx=False,
    icon=str(app_icon),
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="MiVibeRemote",
)
