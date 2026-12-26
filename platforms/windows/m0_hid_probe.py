"""M0 実機確認: Frida HID tap が Xiaomi リモコンの usage を取得できるか。

手順:
1. XiaomiHidReportTap を起動する（内部で UAC _elevation の注入ヘルパーを起動する）
2. UAC ダイアログを「はい」で承認する
3. リモコンのキーを押す → usage が出力される

使い方:
    .venv\Scripts\python.exe -m m0_hid_probe [秒数]
"""
import os
import sys
import time

os.environ.setdefault("REMOTE_BRIDGE_XIAOMI_HID_TAP_PORT", "30684")
sys.path.insert(0, r"D:/AI-Agent/MiVibeRemote/platforms/windows/source")

from bridges.xiaomi.hid_report_tap import (  # noqa: E402
    USAGE_NAMES,
    XiaomiHidReportTap,
    find_rc003_hidogatt_host_pid,
)

DURATION = float(sys.argv[1]) if len(sys.argv) > 1 else 60.0

print("=" * 60, flush=True)
print("M0: Frida HID tap 実機確認", flush=True)
print("=" * 60, flush=True)

pid = find_rc003_hidogatt_host_pid()
print(f"WUDFHost pid: {pid}", flush=True)

tap = XiaomiHidReportTap(report_handler=lambda rid, payload: print(
    f"  REPORT id={rid} usages={sorted(int.from_bytes(payload[i:i+2], 'little') for i in range(0, len(payload), 2))}",
    flush=True,
))
print(f"gadget archive available: {tap.dependency_available}", flush=True)
tap.start()
print("tap started. UAC ダイアログが現れるので「はい」で承認してください。", flush=True)
print(f"その後 {DURATION:.0f} 秒間、リモコンのキーを押してください。", flush=True)

deadline = time.time() + DURATION
while time.time() < deadline:
    time.sleep(0.5)
    active = sorted(tap.active_usages)
    if active:
        names = [USAGE_NAMES.get(u, f"usage:{u:#06x}") for u in active]
        print(f"  [active] {[f'{u:#06x}' for u in active]} {names}", flush=True)

tap.stop()
print("done.", flush=True)
