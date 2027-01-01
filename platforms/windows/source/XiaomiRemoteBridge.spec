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

# The bridge of the glasses speaks (edge-tts), listens (faster-whisper)
# and decodes the Opus of the glasses (av).  Without them the packaged
# program cannot do the voice of the glasses at all.
voice_datas, voice_binaries, voice_hiddenimports = collect_all(
    "edge_tts", include_py_files=False
)
whisper_datas, whisper_binaries, whisper_hiddenimports = collect_all(
    "faster_whisper", include_py_files=False
)
av_datas, av_binaries, av_hiddenimports = collect_all(
    "av", include_py_files=False
)
# faster-whisper runs on ctranslate2, and that one carries its own DLLs
# (ctranslate2.dll, cudnn, OpenMP).  Without them the recognition does
# not start at all.
ct2_datas, ct2_binaries, ct2_hiddenimports = collect_all(
    "ctranslate2", include_py_files=False
)
ort_datas, ort_binaries, ort_hiddenimports = collect_all(
    "onnxruntime", include_py_files=False
)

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
        *voice_binaries,
        *whisper_binaries,
        *av_binaries,
        *ct2_binaries,
        *ort_binaries,
    ],
    datas=[
        *datas,
        *voice_datas,
        *whisper_datas,
        *av_datas,
        *ct2_datas,
        *ort_datas,
    ],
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
        "aiglasses.camera.resize",
        "aiglasses.cli",
        "aiglasses.config",
        "aiglasses.schema",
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
        *voice_hiddenimports,
        *whisper_hiddenimports,
        *av_hiddenimports,
        *ct2_hiddenimports,
        *ort_hiddenimports,
    ],
    excludes=[
        "bridges.t1",
        "bridges.hanvon",
        "bridges.native_audio",
        "licensing",
        "customer_license",
        "frida",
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
