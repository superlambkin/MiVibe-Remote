# ============================================================
#  M0 診断: Frida 注入を管理者で直接実行してエラーを表面化する
#  管理者権限の PowerShell で実行してください:
#    cd D:\AI-Agent\MiVibeRemote\platforms\windows
#    .venv\Scripts\python.exe m0_inject_diag.py
#  ※ 出力にエラーが出る可能性があります（UAC/AV/アクセス権）。
# ============================================================
import os
import sys
import time
from pathlib import Path

ROOT = Path(r"D:/AI-Agent/MiVibeRemote/platforms/windows")
sys.path.insert(0, str(ROOT / "source"))

from bridges.xiaomi import hid_tap_injector as inj  # noqa: E402
from bridges.xiaomi import hid_tap_runtime as rt  # noqa: E402
from bridges.xiaomi.hid_report_tap import find_rc003_hidogatt_host_pid  # noqa: E402

print("=" * 60, flush=True)
print("M0 注入診断", flush=True)
print("=" * 60, flush=True)

print(f"IsUserAnAdmin: {bool(__import__('ctypes').windll.shell32.IsUserAnAdmin())}", flush=True)
print(f"gadget archive available: {rt.gadget_archive_available()}", flush=True)
print(f"gadget archive path: {rt.gadget_archive_path()}", flush=True)

pid = find_rc003_hidogatt_host_pid()
print(f"WUDFHost pid: {pid}", flush=True)
if pid is None:
    print("!! WUDFHost not found — リモコンの BLE HID がホストされていない可能性", flush=True)
    raise SystemExit(1)

print("--- prepare_secure_runtime ---", flush=True)
try:
    dll_path = inj.prepare_secure_runtime()
    print(f"prepared dll: {dll_path}", flush=True)
    print(f"exists: {dll_path.exists()} size={dll_path.stat().st_size if dll_path.exists() else 0}", flush=True)
except Exception as exc:
    print(f"!! prepare failed: {type(exc).__name__}: {exc}", flush=True)
    raise SystemExit(1)

print("--- enable_debug_privilege ---", flush=True)
try:
    inj.enable_debug_privilege()
    print("debug privilege enabled", flush=True)
except Exception as exc:
    print(f"!! debug privilege failed: {type(exc).__name__}: {exc}", flush=True)

print("--- inject_library ---", flush=True)
try:
    inj.inject_library(pid, dll_path)
    print("injection call returned", flush=True)
except Exception as exc:
    print(f"!! inject failed: {type(exc).__name__}: {exc}", flush=True)
    raise SystemExit(1)

print("完了: WUDFHost に gadget が入ったので、tap 側（m0_hid_probe.py）を動.comments", flush=True)
