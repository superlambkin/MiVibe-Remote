"""Six item environment diagnosis for MiVibe Remote (POC_027A / M4).

The check list follows the one POC_027 proved out on this machine:

  1. Bluetooth adapter
  2. remote pairing
  3. ATVV reachability
  4. MyWhisperServer (ASR)
  5. injection privilege
  6. configuration validity

Every check is injected in the runner so the diagnosis can be tested
without hardware, and a check that raises never aborts the whole run.
"""

from __future__ import annotations

import asyncio
import ctypes
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import json
import os
from pathlib import Path
from typing import Callable, Iterable
import urllib.error
import urllib.request


STATUS_OK = "ok"
STATUS_WARN = "warn"
STATUS_FAIL = "fail"

NAME_BLUETOOTH = "Bluetooth アダプタ"
NAME_PAIRING = "リモコンのペアリング"
NAME_GLASSES = "メガネのペアリング"
NAME_ATVV = "ATVV 到達"
NAME_ASR = "MyWhisperServer"
NAME_PRIVILEGE = "注入権限"
NAME_CONFIG = "設定妥当性"
NAME_MICROPHONE = "既定のマイク"

# Stable keys so a front end can translate the check names.
CHECK_KEYS = {
    NAME_BLUETOOTH: "bluetooth",
    NAME_PAIRING: "pairing",
    NAME_GLASSES: "glasses",
    NAME_ATVV: "atvv",
    NAME_ASR: "asr",
    NAME_PRIVILEGE: "privilege",
    NAME_CONFIG: "config",
    NAME_MICROPHONE: "microphone",
}

DEFAULT_ASR_URL = "http://127.0.0.1:9000/asr"
_RADIO_TIMEOUT_S = 5.0
_ATVV_TIMEOUT_S = 8.0

# The hints are fixed sentences, so a table maps them to translatable keys.
HINT_KEYS = {
    "Bluetooth サービスが停止している可能性があります": "doctor.hint.bluetooth.service",
    "Bluetooth 設定を確認してください": "doctor.hint.pairing.settings",
    "winrt 投影が Windows 11 版か確認してください（10.0.28000 以降）": "doctor.hint.atvv.winrt",
    "リモコンの電源を入れて再試行してください": "doctor.hint.atvv.power",
    "リモコンのファームウェアと GATT Tables を確認してください": "doctor.hint.atvv.firmware",
    "MyWhisperServer のログを確認してください": "doctor.hint.asr.log",
    "mivibe.bat asr で MyWhisperServer を起動してください": "doctor.hint.asr.start",
    "MyWhisperServer の起動完了を待って再確認してください": "doctor.hint.asr.wait",
    "mivibe.bat admin で管理者起動すると UAC を 1 回で済みます": "doctor.hint.privilege.admin",
    "設定 UI でリモコンをペアリングしてください": "doctor.hint.config.pair",
    "音声設定は既定値で動作します": "doctor.hint.config.defaults",
    "既定のマイクを CABLE Output にしてください": "doctor.hint.microphone.cable",
    "既定のマイクを確かめられませんでした": "doctor.hint.microphone.unknown",
    "AIグラスの設定でアドレスを指定してください": "doctor.hint.glasses.address",
    "Windows の Bluetooth 設定でメガネをペアリングしてください": "doctor.hint.glasses.pairing",
    "winrt-Windows.Devices.Bluetooth を再インストールしてください": "doctor.hint.winrt.module",
    "Bluetooth ハードウェアが接続されているか確認してください": "doctor.hint.bluetooth.hardware",
    "Windows の設定で Bluetooth をオンにしてください": "doctor.hint.bluetooth.on",
    "Windows の Bluetooth 設定でリモコンをペアリングし直してください": "doctor.hint.pairing.again",
    "詳細をログで確認してください": "doctor.hint.log",
}


@dataclass(frozen=True)
class CheckResult:
    name: str
    status: str
    detail: str
    hint: str = ""
    # The front end translates the detail from these, so the same check can
    # be reported in Japanese, Chinese or English.
    detail_key: str = ""
    params: tuple[tuple[str, object], ...] = ()
    # A hint that is not a fixed sentence carries its own key.
    hint_key: str = ""


def _appdata_config_path() -> Path:
    return (
        Path(os.environ.get("APPDATA", str(Path.home())))
        / "MiVibeRemote"
        / "xiaomi.json"
    )


def load_config_readonly() -> dict:
    """Read the live configuration without creating or migrating it."""

    try:
        return json.loads(_appdata_config_path().read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}


def _run_with_timeout(factory, timeout: float):
    """Run an async factory on a worker thread and give up after ``timeout``.

    The Windows Bluetooth calls cannot be cancelled once they are in flight,
    so the wait happens on a daemon thread.  A radio or remote that is held
    by another process then reports a timeout instead of hanging the whole
    diagnosis.
    """

    import threading

    box: dict[str, object] = {}

    def _worker():
        try:
            box["value"] = asyncio.run(factory())
        except BaseException as exc:  # noqa: BLE001 - reported to the caller
            box["error"] = exc

    thread = threading.Thread(target=_worker, daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        raise TimeoutError(f"timed out after {timeout:.0f}s")
    if "error" in box:
        raise box["error"]  # type: ignore[misc]
    return box.get("value")


async def _await_device(device_type, value: int):
    """Await the WinRT device lookup inside a coroutine."""

    return await device_type.from_bluetooth_address_async(value)


def check_bluetooth_radio() -> CheckResult:
    """Report whether a Bluetooth radio exists and is switched on."""

    try:
        from winrt.windows.devices.bluetooth import BluetoothAdapter
    except ImportError as exc:
        return CheckResult(
            name=NAME_BLUETOOTH,
            status=STATUS_FAIL,
            detail=f"WinRT Bluetooth モジュールを読み込めません: {exc}",
            detail_key="doctor.detail.bluetooth.module",
            params=(("error", str(exc)),),
            hint="winrt-Windows.Devices.Bluetooth を再インストールしてください",
        )

    async def _probe():
        adapter = await BluetoothAdapter.get_default_async()
        if adapter is None:
            return None
        return await adapter.get_radio_async()

    try:
        radio = _run_with_timeout(_probe, _RADIO_TIMEOUT_S)
    except Exception as exc:  # noqa: BLE001 - a diagnosis never raises
        return CheckResult(
            name=NAME_BLUETOOTH,
            status=STATUS_FAIL,
            detail=f"Bluetooth ラジオを確認できませんでした: {exc}",
            detail_key="doctor.detail.bluetooth.error",
            params=(("error", str(exc)),),
            hint="Bluetooth サービスが停止している可能性があります",
        )

    if radio is None:
        return CheckResult(
            name=NAME_BLUETOOTH,
            status=STATUS_FAIL,
            detail="Bluetooth ラジオが見つかりません",
            detail_key="doctor.detail.bluetooth.missing",
            hint="Bluetooth ハードウェアが接続されているか確認してください",
        )
    state = getattr(radio, "state", None)
    try:
        from winrt.windows.devices.radios import RadioState

        state_name = RadioState(int(state)).name
        is_on = int(state) == int(RadioState.ON)
    except Exception:  # noqa: BLE001 - fall back to the raw value
        state_name = str(state)
        is_on = str(state).lower().startswith("on")

    if is_on:
        return CheckResult(
            name=NAME_BLUETOOTH,
            status=STATUS_OK,
            detail=f"Bluetooth ラジオは {state_name} です",
            detail_key="doctor.detail.bluetooth.on",
            params=(("state", state_name),),
        )
    return CheckResult(
        name=NAME_BLUETOOTH,
        status=STATUS_WARN,
        detail=f"Bluetooth ラジオの状態は {state_name} です",
        detail_key="doctor.detail.bluetooth.state",
        params=(("state", state_name),),
        hint="Windows の設定で Bluetooth をオンにしてください",
    )


def _address_int(address: str | None) -> int | None:
    if not address:
        return None
    cleaned = address.replace(":", "").replace("-", "")
    try:
        return int(cleaned, 16)
    except ValueError:
        return None


def check_remote_paired(address: str | None) -> CheckResult:
    """Report whether the configured remote is paired with this PC."""

    value = _address_int(address)
    if value is None:
        return CheckResult(
            name=NAME_PAIRING,
            status=STATUS_FAIL,
            detail="設定にリモコンの BLE アドレスがありません",
            hint="設定 UI でリモコンをペアリングしてください",
        )

    try:
        from winrt.windows.devices.bluetooth import BluetoothLEDevice
    except ImportError as exc:
        return CheckResult(
            name=NAME_PAIRING,
            status=STATUS_FAIL,
            detail=f"WinRT Bluetooth モジュールを読み込めません: {exc}",
            hint="winrt-Windows.Devices.Bluetooth を再インストールしてください",
        )

    try:
        device = _run_with_timeout(
            lambda: _await_device(BluetoothLEDevice, value),
            _ATVV_TIMEOUT_S,
        )
    except Exception as exc:  # noqa: BLE001 - a diagnosis never raises
        return CheckResult(
            name=NAME_PAIRING,
            status=STATUS_FAIL,
            detail=f"ペアリングを確認できませんでした: {exc}",
            hint="Bluetooth 設定を確認してください",
        )

    if device is None:
        return CheckResult(
            name=NAME_PAIRING,
            status=STATUS_FAIL,
            detail=f"{address} のペアリング情報がありません",
            detail_key="doctor.detail.pairing.missing",
            params=(("address", address),),
            hint="Windows の Bluetooth 設定でリモコンをペアリングし直してください",
        )
    return CheckResult(
        name=NAME_PAIRING,
        status=STATUS_OK,
        detail=f"{address} はペアリング済み（{device.name}）",
        detail_key="doctor.detail.pairing.ok",
        params=(("address", address), ("device", device.name)),
    )


def _device_is_connected(device) -> bool:
    """Tell whether a Bluetooth device is connected right now."""

    status = getattr(device, "connection_status", None)
    if status is None:
        return False
    try:
        from winrt.windows.devices.bluetooth import BluetoothConnectionStatus
    except ImportError:
        return str(status).casefold() == "connected"
    try:
        return int(status) == int(BluetoothConnectionStatus.CONNECTED)
    except (TypeError, ValueError):
        return str(status).casefold() == "connected"


def check_glasses_paired(
    address: str | None,
    device_check: Callable[[int], object] | None = None,
) -> CheckResult:
    """Report whether the AI glasses are paired with this PC.

    The glasses are a classic Bluetooth device, so Windows is asked about
    them the same way the remote is asked.
    """

    value = _address_int(address)
    if value is None:
        # The glasses are not for everyone, so this is only a warning.
        return CheckResult(
            name=NAME_GLASSES,
            status=STATUS_WARN,
            detail="設定にメガネのアドレスがありません",
            detail_key="doctor.detail.glasses.noaddress",
            hint="AIグラスの設定でアドレスを指定してください",
        )

    if device_check is None:
        try:
            from winrt.windows.devices.bluetooth import BluetoothDevice
        except ImportError as exc:
            return CheckResult(
                name=NAME_GLASSES,
                status=STATUS_FAIL,
                detail=f"WinRT Bluetooth モジュールを読み込めません: {exc}",
                hint="winrt-Windows.Devices.Bluetooth を再インストールしてください",
            )

        def device_check(value: int):
            return _run_with_timeout(
                lambda: _await_device(BluetoothDevice, value),
                _ATVV_TIMEOUT_S,
            )

    try:
        device = device_check(value)
    except Exception as exc:  # noqa: BLE001 - a diagnosis never raises
        return CheckResult(
            name=NAME_GLASSES,
            status=STATUS_FAIL,
            detail=f"メガネの接続を確認できませんでした: {exc}",
            hint="Bluetooth 設定を確認してください",
        )

    if device is None:
        return CheckResult(
            name=NAME_GLASSES,
            status=STATUS_FAIL,
            detail=f"{address} のペアリング情報がありません",
            detail_key="doctor.detail.glasses.missing",
            params=(("address", address),),
            hint="Windows の Bluetooth 設定でメガネをペアリングしてください",
        )

    name = str(getattr(device, "name", "") or "")
    if _device_is_connected(device):
        return CheckResult(
            name=NAME_GLASSES,
            status=STATUS_OK,
            detail=f"{address} は接続しています（{name}）",
            detail_key="doctor.detail.glasses.ok",
            params=(("address", address), ("device", name)),
        )
    return CheckResult(
        name=NAME_GLASSES,
        status=STATUS_WARN,
        detail=f"{address} はペアリング済みですが今は未接続です（{name}）",
        detail_key="doctor.detail.glasses.idle",
        params=(("address", address), ("device", name)),
    )


def check_atvv_reachable(address: str | None) -> CheckResult:
    """Report whether the ATVV vendor service answers on the remote."""

    value = _address_int(address)
    if value is None:
        return CheckResult(
            name=NAME_ATVV,
            status=STATUS_FAIL,
            detail="設定にリモコンの BLE アドレスがありません",
            hint="設定 UI でリモコンをペアリングしてください",
        )

    try:
        from winrt.windows.devices.bluetooth import BluetoothLEDevice

        from bridges.xiaomi.atvv_record import VOICE_SERVICE_UUID

        async def _probe():
            device = await BluetoothLEDevice.from_bluetooth_address_async(value)
            if device is None:
                return None
            return await device.get_gatt_services_async()

        services = _run_with_timeout(_probe, _ATVV_TIMEOUT_S)
    except Exception as exc:  # noqa: BLE001 - a diagnosis never raises
        return CheckResult(
            name=NAME_ATVV,
            status=STATUS_FAIL,
            detail=f"ATVV サービスに到達できませんでした: {exc}",
            hint="winrt 投影が Windows 11 版か確認してください（10.0.28000 以降）",
        )

    if services is None:
        return CheckResult(
            name=NAME_ATVV,
            status=STATUS_FAIL,
            detail="リモコンに接続できませんでした",
            hint="リモコンの電源を入れて再試行してください",
        )
    uuids = [str(item.uuid).casefold() for item in services.services]
    if VOICE_SERVICE_UUID.casefold() not in uuids:
        return CheckResult(
            name=NAME_ATVV,
            status=STATUS_WARN,
            detail="ATVV サービスが見つかりません",
            detail_key="doctor.detail.atvv.missing",
            hint="リモコンのファームウェアと GATT Tables を確認してください",
        )
    return CheckResult(
        name=NAME_ATVV,
        status=STATUS_OK,
        detail="ATVV サービスに到達しました",
        detail_key="doctor.detail.atvv.ok",
    )


def asr_health_url(asr_url: str) -> str:
    """Return the health endpoint that belongs to an ASR endpoint URL.

    The configured URL points at the transcription endpoint
    (``http://127.0.0.1:9000/asr``) while the health endpoint lives on the
    server root (``http://127.0.0.1:9000/health``).
    """

    base = asr_url.strip().rstrip("/")
    if base.endswith("/asr"):
        base = base[: -len("/asr")]
    return f"{base}/health"


def check_asr_health(url: str) -> CheckResult:
    """Report whether the ASR backend answers."""

    health = asr_health_url(url)
    try:
        with urllib.request.urlopen(health, timeout=3) as response:
            code = response.getcode()
    except urllib.error.HTTPError as exc:
        return CheckResult(
            name=NAME_ASR,
            status=STATUS_FAIL,
            detail=f"ASR の health が {exc.code} を返しました（{health}）",
            detail_key="doctor.detail.asr.code",
            params=(("code", exc.code), ("url", health)),
            hint="MyWhisperServer のログを確認してください",
        )
    except Exception as exc:  # noqa: BLE001 - a diagnosis never raises
        return CheckResult(
            name=NAME_ASR,
            status=STATUS_FAIL,
            detail=f"ASR に接続できません: {exc}",
            detail_key="doctor.detail.asr.error",
            params=(("error", str(exc)),),
            hint="mivibe.bat asr で MyWhisperServer を起動してください",
        )
    if code != 200:
        return CheckResult(
            name=NAME_ASR,
            status=STATUS_WARN,
            detail=f"ASR の health が {code} を返しました（{health}）",
            detail_key="doctor.detail.asr.code",
            params=(("code", code), ("url", health)),
            hint="MyWhisperServer の起動完了を待って再確認してください",
        )
    return CheckResult(name=NAME_ASR, status=STATUS_OK, detail=f"ASR は応答しています（{health}）",
        detail_key="doctor.detail.asr.ok",
        params=(("url", health),))


def check_injection_privilege(is_admin: bool | None = None) -> CheckResult:
    """Report whether the process may inject the Gadget into WUDFHost."""

    if is_admin is None:
        try:
            is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
        except Exception as exc:  # noqa: BLE001 - a diagnosis never raises
            return CheckResult(
                name=NAME_PRIVILEGE,
                status=STATUS_WARN,
                detail=f"権限を確認できませんでした: {exc}",
            )
    if is_admin:
        return CheckResult(
            name=NAME_PRIVILEGE,
            status=STATUS_OK,
            detail="管理者権限で実行されています",
            detail_key="doctor.detail.privilege.admin",
        )
    return CheckResult(
        name=NAME_PRIVILEGE,
        status=STATUS_WARN,
        detail="一般権限で実行されています",
            detail_key="doctor.detail.privilege.normal",
        hint="mivibe.bat admin で管理者起動すると UAC を 1 回で済みます",
    )


def check_config_validity(config: dict) -> CheckResult:
    """Report whether the live configuration is usable."""

    address = str(config.get("address") or "")
    voice = config.get("voice") or {}
    if not address:
        return CheckResult(
            name=NAME_CONFIG,
            status=STATUS_FAIL,
            detail="設定にリモコンの BLE アドレスがありません",
            detail_key="doctor.detail.config.noaddress",
            hint="設定 UI でリモコンをペアリングしてください",
        )

    if not voice:
        return CheckResult(
            name=NAME_CONFIG,
            status=STATUS_WARN,
            detail=f"address={address}（voice セクションなし）",
            detail_key="doctor.detail.config.novoice",
            params=(("address", address),),
            hint="音声設定は既定値で動作します",
        )

    text_mode = bool(voice.get("text_mode"))
    asr_url = str(voice.get("asr_url") or DEFAULT_ASR_URL)
    language = str(voice.get("asr_language") or "ja")
    hold_ms = int(voice.get("min_hold_ms") or 1000)
    detail = (
        f"address={address} text_mode={text_mode} asr={asr_url} "
        f"language={language} min_hold_ms={hold_ms}"
    )
    params = (
        ("address", address),
        ("text_mode", text_mode),
        ("asr", asr_url),
        ("language", language),
        ("hold_ms", hold_ms),
    )
    if text_mode:
        return CheckResult(
            name=NAME_CONFIG,
            status=STATUS_OK,
            detail=detail,
            detail_key="doctor.detail.config.summary",
            params=params,
        )
    return CheckResult(
        name=NAME_CONFIG,
        status=STATUS_OK,
        detail=detail + "（text_mode が無効なので VB-CABLE が必要です）",
        detail_key="doctor.detail.config.cable",
        params=params,
    )


def check_default_microphone() -> CheckResult:
    """Report whether the microphone of Windows is the virtual cable.

    The voice typing of Windows listens to the default microphone.  When
    that is the output of the virtual cable, it hears the remote instead
    of the microphone of the room.
    """

    try:
        import sounddevice as sd

        device = sd.default.device
        try:
            # The pair of the default devices answers with an index.
            index = device[0]
        except (TypeError, IndexError, KeyError):
            index = getattr(device, "input", device)
        name = str(sd.query_devices(int(index))["name"])
    except Exception as exc:  # noqa: BLE001 - the check never breaks the report
        return CheckResult(
            name=NAME_MICROPHONE,
            status=STATUS_WARN,
            detail=f"既定のマイクを確かめられませんでした: {exc}",
            detail_key="doctor.detail.microphone.unknown",
            params=(("error", str(exc)),),
            hint="既定のマイクを確かめられませんでした",
        )
    if "cable output" in name.casefold():
        return CheckResult(
            name=NAME_MICROPHONE,
            status=STATUS_OK,
            detail=f"{name}（リモコンのマイクです）",
            detail_key="doctor.detail.microphone.cable",
            params=(("device", name),),
        )
    return CheckResult(
        name=NAME_MICROPHONE,
        status=STATUS_WARN,
        detail=f"{name}（リモコンのマイクではありません）",
        detail_key="doctor.detail.microphone.notCable",
        params=(("device", name),),
        hint="既定のマイクを CABLE Output にしてください",
    )


def glasses_address(config: dict | None = None) -> str:
    """The address of the AI glasses, from their own settings.

    The glasses are the master of their settings, so the bridge of the
    glasses is asked.  The file is read, so the answer comes right away
    and the diagnosis does not wait for the network.
    """

    try:
        from standalone import glass_bridge

        return glass_bridge.glasses_address()
    except Exception:  # noqa: BLE001 - no address is a warning, not a fault
        return ""


def run_doctor_checks(
    config: dict | None = None,
    *,
    radio_check: Callable[[], CheckResult] | None = None,
    pairing_check: Callable[[str | None], CheckResult] | None = None,
    glasses_check: Callable[[str | None], CheckResult] | None = None,
    atvv_check: Callable[[str | None], CheckResult] | None = None,
    health_check: Callable[[str], CheckResult] | None = None,
    privilege_check: Callable[[], CheckResult] | None = None,
    config_check: Callable[[], CheckResult] | None = None,
    microphone_check: Callable[[], CheckResult] | None = None,
) -> list[CheckResult]:
    """Run the checks and return the results in display order."""

    if config is None:
        config = load_config_readonly()
    asr_url = str((config.get("voice") or {}).get("asr_url") or DEFAULT_ASR_URL)
    address = config.get("address")
    glasses = glasses_address(config)

    def _config_runner() -> CheckResult:
        if config_check is not None:
            return config_check()
        return check_config_validity(config)

    checks: list[tuple[str, str, Callable[[], CheckResult]]] = [
        (NAME_BLUETOOTH, "radio", lambda: (radio_check or check_bluetooth_radio)()),
        (
            NAME_PAIRING,
            "pairing",
            lambda: (pairing_check or check_remote_paired)(address),
        ),
        (
            NAME_GLASSES,
            "glasses",
            lambda: (glasses_check or check_glasses_paired)(glasses),
        ),
        (
            NAME_ATVV,
            "atvv",
            lambda: (atvv_check or check_atvv_reachable)(address),
        ),
        (
            NAME_ASR,
            "health",
            lambda: (health_check or check_asr_health)(asr_url),
        ),
        (
            NAME_PRIVILEGE,
            "privilege",
            lambda: (privilege_check or check_injection_privilege)(),
        ),
        (NAME_CONFIG, "config", _config_runner),
        (
            NAME_MICROPHONE,
            "microphone",
            lambda: (microphone_check or check_default_microphone)(),
        ),
    ]

    results: list[CheckResult] = []
    # The checks run at the same time, so the answer takes as long as the
    # slowest check and not as long as all of them together.  The order
    # of the screen is kept, because the results are put back in the
    # order of the checks.
    with ThreadPoolExecutor(max_workers=len(checks)) as pool:
        futures = [
            pool.submit(_run_one_check, name, run) for name, _kind, run in checks
        ]
        results = [future.result() for future in futures]
    return results


def _run_one_check(name: str, run: Callable[[], CheckResult]) -> CheckResult:
    """Run one check and turn a failure into a result.

    A diagnosis never raises, so the other checks still answer.
    """

    try:
        return run()
    except Exception as exc:  # noqa: BLE001 - a diagnosis never raises
        return CheckResult(
            name=name,
            status=STATUS_FAIL,
            detail=f"確認中に例外が発生しました: {exc}",
            detail_key="doctor.detail.error",
            params=(("error", str(exc)),),
            hint="詳細をログで確認してください",
            hint_key="doctor.hint.log",
        )


def render_check_line(result: CheckResult) -> str:
    marks = {STATUS_OK: "[OK]", STATUS_WARN: "[!!]", STATUS_FAIL: "[NG]"}
    line = f"{marks.get(result.status, '[??]')} {result.name} - {result.detail}"
    if result.hint:
        line = f"{line}\n      hint: {result.hint}"
    return line


def render_report(results: Iterable[CheckResult]) -> str:
    items = list(results)
    ok = sum(1 for item in items if item.status == STATUS_OK)
    warn = sum(1 for item in items if item.status == STATUS_WARN)
    fail = sum(1 for item in items if item.status == STATUS_FAIL)
    lines = [
        "=" * 64,
        "MiVibe Remote doctor (POC_027A)",
        "=" * 64,
    ]
    lines.extend(render_check_line(item) for item in items)
    lines.append("-" * 64)
    lines.append(f"ok={ok} warn={warn} fail={fail}")
    return "\n".join(lines)


def results_to_json(results: Iterable[CheckResult]) -> str:
    payload = [
        {
            "name": item.name,
            "status": item.status,
            "detail": item.detail,
            "hint": item.hint,
        }
        for item in results
    ]
    return json.dumps(payload, ensure_ascii=False, indent=2)


def exit_code_for(results: Iterable[CheckResult]) -> int:
    return 1 if any(item.status == STATUS_FAIL for item in results) else 0


def main(argv: list[str] | None = None) -> int:
    """Command line entry point (``python -m standalone.mivibe_doctor``)."""

    import argparse

    parser = argparse.ArgumentParser(description="MiVibe Remote environment doctor")
    parser.add_argument("--json", action="store_true", help="print the results as JSON")
    arguments = parser.parse_args(argv)

    results = run_doctor_checks()
    if arguments.json:
        print(results_to_json(results))
    else:
        print(render_report(results))
    return exit_code_for(results)


if __name__ == "__main__":
    raise SystemExit(main())
