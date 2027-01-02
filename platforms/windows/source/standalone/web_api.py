"""Local HTTP API for the React settings window (POC_027A).

The Python process keeps ownership of the configuration, the bridge and the
voice path.  The React front end only talks to this API, so the same
behaviour is available whether the window is opened from the tray or from
a browser.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import copy
import json
import os
import queue
import threading
import time
from pathlib import Path
import traceback
from typing import Any, Callable, Mapping
import urllib.parse

from standalone import autostart as autostart_module
from standalone import screen_capture
from standalone.foreground import detect_foreground, profile_for_process
from standalone.mivibe_doctor import (
    CHECK_KEYS,
    HINT_KEYS,
    STATUS_FAIL,
    STATUS_OK,
    STATUS_WARN,
    exit_code_for,
    render_check_line,
    run_doctor_checks,
)


JSON_HEADERS = "application/json; charset=utf-8"



class EventHub:
    """Broadcast the notices of the bridge to every open window.

    The application can be shown in its own window and in a browser at the
    same time, so the events go to all of them.
    """

    def __init__(self) -> None:
        self.subscribers: list[queue.Queue[dict]] = []
        self.lock = threading.Lock()

    def subscribe(self) -> queue.Queue[dict]:
        channel: queue.Queue[dict] = queue.Queue(maxsize=64)
        with self.lock:
            self.subscribers.append(channel)
        return channel

    def unsubscribe(self, channel: queue.Queue[dict]) -> None:
        with self.lock:
            if channel in self.subscribers:
                self.subscribers.remove(channel)

    def publish(self, event: dict) -> None:
        with self.lock:
            channels = list(self.subscribers)
        for channel in channels:
            try:
                channel.put_nowait(event)
            except queue.Full:
                pass


class ApiError(Exception):
    """Raised when a request cannot be served.

    The words of the error carry a key, so the window can say them in the
    language of the user.  The message is the one that is seen when the
    key is not known.
    """

    def __init__(
        self,
        status: int,
        message: str,
        key: str = "",
        params: Mapping[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.message = message
        self.key = key
        self.params = dict(params or {})


@dataclass
class ApiContext:
    """Everything the API needs to answer a request."""

    config_path: Path
    keys_path: Path
    log_dir: Path
    worker_status: Callable[[], Mapping[str, Any]] = lambda: {}
    restart_bridge: Callable[[], int] | None = None
    reset_system: Callable[[], dict] | None = None
    pick_file: Callable[[], str | None] | None = None
    # Ask the user for a folder.  The path is empty when there is none.
    pick_folder: Callable[[], str] = lambda: ""
    # Write one picture where the user wants it.  The path is empty when
    # the place was not chosen.
    save_picture: Callable[[str], str] = lambda name: ""
    run_action: Callable[[Any], str] | None = None
    apply_preset: Callable[[str], str] | None = None
    cycle_preset: Callable[[], str] | None = None
    recent_keys: Callable[[], list[dict]] | None = None
    # The battery of the remote and of the glasses, in percent.
    battery: Callable[[], dict] = lambda: {}
    # Whether the glasses answer over Bluetooth.  It is None when they
    # have not been asked yet.
    glasses_bluetooth: Callable[[], bool | None] = lambda: None
    # Whether the glasses are currently charging (None when unknown).
    glasses_charging: Callable[[], bool | None] = lambda: None
    # The network of the glasses, as the screen shows it.
    glasses_wifi: Callable[[], dict] = lambda: {}
    # Ask the glasses for a fresh answer, and give it back.
    refresh_glasses: Callable[[], dict] = lambda: {}
    foreground_app: Callable[[], Any] | None = None
    events: "EventHub | None" = None
    run_power_action: Callable[[], str] | None = None
    available_presets: Callable[[], list[str]] | None = None
    autostart_value_name: str = autostart_module.DEFAULT_VALUE_NAME
    autostart_command: Callable[[], str] = autostart_module.pythonw_autostart_command
    # Put the window away while the user clicks on the screen, and show
    # it again afterwards.
    set_window_visible: Callable[[bool], bool] = lambda visible: False
    # The window that shows the time that is left.
    capture_overlay: Callable[[int], Any] | None = None
    # Show the picture that the user picked in the tray and the window.
    refresh_icon: Callable[[], None] = lambda: None
    # The report of the checks, so the answer is fast.
    doctor: "DoctorReport" = field(default_factory=lambda: DoctorReport())
    extra: dict[str, Any] = field(default_factory=dict)


def _read_json(path: Path) -> dict:
    """Read a stored configuration file.

    The reader of the shared configuration recovers a damaged file from its
    backup, so the window shows the last good state instead of an empty
    form.
    """

    from bridges.xiaomi.xiaomi_config import read_config_file

    return read_config_file(path)


def _write_json(path: Path, payload: dict) -> None:
    """Store a configuration file.

    The write is atomic and takes the same lock as the bridge worker, so
    the file is never half written and the two processes do not overwrite
    each other.
    """

    from bridges.xiaomi.xiaomi_config import write_config_file

    write_config_file(path, payload)


def _read_body(request) -> dict:
    try:
        length = int(request.headers.get("Content-Length", "0"))
    except (TypeError, ValueError):
        length = 0
    raw = request.rfile.read(length) if length > 0 else b""
    if not raw:
        raise ApiError(
            400,
            "リクエストボディがありません",
            key="api.error.noBody",
        )
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ApiError(
            400,
            f"JSON を解釈できません: {exc}",
            key="api.error.badJson",
            params={"error": exc},
        ) from None
    if not isinstance(payload, dict):
        raise ApiError(
            400,
            "リクエストボディはオブジェクトである必要があります",
            key="api.error.bodyNotObject",
        )
    return payload


def build_state(context: ApiContext) -> dict:
    """Collect everything the front end needs for one render."""

    from bridges.xiaomi.xiaomi_config import preset_switch_setting

    config = _read_json(context.config_path)
    keys = _read_json(context.keys_path)
    command = context.autostart_command()
    active = str(config.get("active_preset") or "")
    # The key with the switch action uses the target of the profile in use,
    # the same target that the switch key of the remote uses.
    cycle_target = str(preset_switch_setting(config, active).get("target") or active)
    # The name that every profile shows.
    preset_names = _preset_names(keys)
    return {
        "config": config,
        "bindings": keys,
        "status": dict(context.worker_status()),
        "autostart": {
            "enabled": autostart_module.autostart_enabled(
                autostart_module.read_run_values(context.autostart_value_name),
                context.autostart_value_name,
                command or None,
            ),
            "command": command,
        },
        "logs": _log_tail(context.log_dir, glasses_dir=_glasses_log_dir(context)),
        # The profile that a key with the cycle action switches to now.
        "cycle_target": cycle_target,
        "battery": context.battery(),
        # Whether the glasses answer over Bluetooth.  The battery is
        # another thing, and it can be missing while they are there.
        "glasses_bluetooth": context.glasses_bluetooth(),
        # Whether the glasses are currently charging (E09 BLE protocol).
        "glasses_charging": context.glasses_charging(),
        # The network of the glasses, so the screen can show it.
        "glasses_wifi": context.glasses_wifi(),
        # The name of every profile of the user, so the window can show it.
        "preset_names": preset_names,
        # The applications that have a profile of their own.
        "preset_processes": _process_map(context),
        "preset_follow_foreground": bool(
            config.get("preset_follow_foreground", False)
        ),
    }


def _pick_log_encoding(runs: list[bytes]) -> str:
    """Return the code page that fits every part of a log.

    A message of Windows comes in the code page of the writer, which is
    not always the code page of the system.  The code page that reads all
    the parts of the file is the one that was used.
    """

    for encoding in ("mbcs", "cp932", "cp936", "cp949", "cp1252"):
        try:
            for run in runs:
                run.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
        return encoding
    return "utf-8"


def _decode_log(raw: bytes) -> str:
    """Read a log, whatever code page its writer used.

    The Python part of a log is UTF-8.  The parts that are not UTF-8 come
    from another program, so they are read with the code page that fits
    all of them.
    """

    lines = raw.splitlines()
    decoded: list[str] = []
    runs: list[bytes] = []
    for line in lines:
        try:
            decoded.append(line.decode("utf-8"))
        except UnicodeDecodeError:
            decoded.append("")
            runs.append(line)
    if not runs:
        return "\n".join(decoded)
    encoding = _pick_log_encoding(runs)
    index = 0
    for position, line in enumerate(lines):
        try:
            line.decode("utf-8")
            continue
        except UnicodeDecodeError:
            pass
        decoded[position] = runs[index].decode(encoding, errors="replace")
        index += 1
    return "\n".join(decoded)


# The logs of the glasses are marked with this prefix in the state, so
# the screen can tell them apart from the logs of the program.
GLASSES_LOG_PREFIX = "AIGlasses/"


def _glasses_log_dir(context: ApiContext) -> Path:
    """The folder where the bridge of the glasses keeps its log."""

    from standalone import glass_bridge

    told = context.extra.get("glasses_log_dir")
    if isinstance(told, Path):
        return told
    return glass_bridge.log_directory()


def _read_log_tail_bytes(path: Path, max_bytes: int = 131_072) -> bytes:
    """Read only the trailing chunk of a log file to avoid loading multi-MB logs."""
    try:
        with path.open("rb") as fh:
            fh.seek(0, os.SEEK_END)
            size = fh.tell()
            start = max(0, size - max_bytes)
            fh.seek(start)
            data = fh.read()
        if start > 0:
            nl = data.find(b"\n")
            if nl != -1:
                data = data[nl + 1 :]
        return data
    except OSError:
        return b""


def _log_tail(log_dir: Path, lines: int = 80, glasses_dir: Path | None = None) -> list[dict]:
    entries: list[dict] = []
    if not log_dir.is_dir():
        return entries
    for path in sorted(log_dir.glob("*.log")):
        if not path.is_file():
            continue
        raw = _read_log_tail_bytes(path)
        content = _decode_log(raw).splitlines()
        entries.append({"name": path.name, "lines": content[-lines:]})

    # The glasses keep their own log in their own folder, so the state
    # screen can show it beside the logs of the program.  The name is
    # marked, so the two cannot be mistaken for each other.
    if glasses_dir is not None and glasses_dir.is_dir():
        for path in sorted(glasses_dir.glob("*.log")):
            if not path.is_file():
                continue
            raw = _read_log_tail_bytes(path)
            content = _decode_log(raw).splitlines()
            entries.append(
                {f"name": GLASSES_LOG_PREFIX + path.name, "lines": content[-lines:]}
            )
    return entries


def _clear_log(context: ApiContext, payload: dict) -> dict:
    """Empty one log file.

    The workers keep the file open in append mode, so emptying it does not
    stop them from writing.  Only a plain log file of the log folder is
    accepted, so the request cannot reach another file.
    """

    name = str(payload.get("name") or "").strip()
    if not name:
        raise ApiError(
            400,
            "ログ名が指定されていません",
            key="api.error.noLogName",
        )
    if not name.endswith(".log"):
        raise ApiError(
            400,
            "ログ名が正しくありません",
            key="api.error.badLogName",
        )

    # The log of the glasses is marked with its folder, so the file of
    # the glasses is emptied, and the file of the program is not.
    if name.startswith(GLASSES_LOG_PREFIX):
        rest = name[len(GLASSES_LOG_PREFIX) :]
        if Path(rest).name != rest:
            raise ApiError(
                400,
                "ログ名が正しくありません",
                key="api.error.badLogName",
            )
        folder = _glasses_log_dir(context)
        if not folder.is_dir():
            raise ApiError(
                404,
                "ログが見つかりません",
                key="api.error.noSuchLog",
            )
        try:
            target = (folder / rest).resolve()
            target.relative_to(folder.resolve())
        except (OSError, ValueError):
            raise ApiError(
                400,
                "ログ名が正しくありません",
                key="api.error.badLogName",
            ) from None
    else:
        if Path(name).name != name:
            raise ApiError(
                400,
                "ログ名が正しくありません",
                key="api.error.badLogName",
            )
        folder = context.log_dir
        if not folder.is_dir():
            raise ApiError(
                404,
                "ログが見つかりません",
                key="api.error.noSuchLog",
            )
        try:
            target = (folder / name).resolve()
            target.relative_to(folder.resolve())
        except (OSError, ValueError):
            raise ApiError(
                400,
                "ログ名が正しくありません",
                key="api.error.badLogName",
            ) from None
    if not target.is_file():
        raise ApiError(
            404,
            "ログが見つかりません",
            key="api.error.noSuchLog",
        )
    try:
        with target.open("w", encoding="utf-8"):
            pass
    except OSError as exc:
        raise ApiError(
            500,
            f"ログを消去できません: {exc}",
            key="api.error.clearLogFailed",
            params={"error": exc},
        ) from None
    return {"name": name, "cleared": True}


def _open_bluetooth_settings() -> dict:
    """Open the Bluetooth settings of Windows.

    The pairing and the removal of a device is the work of Windows, so
    the app leads the user to the place where it is done.
    """

    try:
        os.startfile("ms-settings:bluetooth")
    except OSError as exc:  # noqa: BLE001 - the settings may be missing
        # web_api には _log がない。呼ぶと NameError になり、画面には
        # 500 が返る（Logger に出すのは上Caller の責務）。
        _log_traceback()
        return {"opened": False, "error": f"{type(exc).__name__}: {exc}"}
    return {"opened": True}


def _doctor_payload() -> dict:
    results = run_doctor_checks()
    return {
        "items": [
            {
                "name": item.name,
                "key": CHECK_KEYS.get(item.name, item.name),
                "status": item.status,
                "detail": item.detail,
                "detail_key": item.detail_key,
                "params": {key: value for key, value in item.params},
                "hint": item.hint,
                "hint_key": item.hint_key or HINT_KEYS.get(item.hint, ""),
                "line": render_check_line(item),
            }
            for item in results
        ],
        "ok": sum(1 for item in results if item.status == STATUS_OK),
        "warn": sum(1 for item in results if item.status == STATUS_WARN),
        "fail": sum(1 for item in results if item.status == STATUS_FAIL),
        "exit_code": exit_code_for(results),
    }


class DoctorReport:
    """The report of the checks, so the answer is fast.

    One of the checks waits for the voice server, and a server that is
    not there takes a while to say so.  The report is therefore kept, and
    a new one is made in the background, so the screen of the checks
    opens at once.
    """

    def __init__(self, fresh_after: float = 30.0) -> None:
        # The seconds the report is used before a new one is made.
        self.fresh_after = fresh_after
        self._lock = threading.Lock()
        self._payload: dict = {"items": [], "ok": 0, "warn": 0, "fail": 0, "exit_code": 0}
        self._made_at = 0.0
        self._thread: threading.Thread | None = None

    def payload(self, refresh: bool = False) -> dict:
        """The report of the checks, made at once when there is one.

        With `refresh` the report is made again, and the answer waits
        for it.  It is used when the user asks for the checks to be done
        again.
        """

        with self._lock:
            fresh = (time.monotonic() - self._made_at) < self.fresh_after
            first = self._made_at == 0.0
            if not fresh and not first and self._thread is None:
                self._start_in_the_background()
            payload = copy.deepcopy(self._payload)
        if first or refresh:
            # There is no report yet, or the user asked for a new one.
            # The lock is not held here, so the report that is made in
            # the background does not wait for this one.
            self._make()
            with self._lock:
                payload = copy.deepcopy(self._payload)
        return payload

    def wait_for_the_background(self, seconds: float = 5.0) -> None:
        """Wait for the report that is made in the background."""

        thread = self._thread
        if thread is not None:
            thread.join(timeout=seconds)
        with self._lock:
            self._thread = None

    def _start_in_the_background(self) -> None:
        def run() -> None:
            try:
                self._make()
            finally:
                # 終わったら「いま作っている」を降ろす。降ろさないと、
                # 終わった thread が残ったままになり、**二度と
                # バックグラウンドの更新が始まらない**。
                with self._lock:
                    self._thread = None

        self._thread = threading.Thread(
            target=run,
            name="mivibe-doctor",
            daemon=True,
        )
        self._thread.start()

    def _make(self) -> None:
        try:
            payload = _doctor_payload()
        except Exception as exc:  # noqa: BLE001 - the report says it
            payload = {
                "items": [],
                "ok": 0,
                "warn": 0,
                "fail": 0,
                "exit_code": 1,
                "error": str(exc),
            }
        with self._lock:
            self._payload = payload
            self._made_at = time.monotonic()


def _save_config(context: ApiContext, payload: dict) -> dict:
    config = payload.get("config")
    if not isinstance(config, dict):
        raise ApiError(
            400,
            "config オブジェクトがありません",
            key="api.error.noConfigObject",
        )

    from bridges.xiaomi.xiaomi_config import _FileLock, apply_voice_text_settings

    # 読む・直す・書くを**ひとつの鎖**の中でやる。別のスレッド
    # （画面の監視など）が同じファイルを書くと、的变化が**消える**。
    # _FileLock は同じスレッドからの再入を許すので、死locksない。
    with _FileLock(context.config_path):
        current = _read_json(context.config_path)
        merged = dict(current)
        merged.update(config)
        if "voice" in config:
            try:
                apply_voice_text_settings(merged, merged.get("voice") or {})
            except ValueError as exc:
                raise ApiError(400, str(exc)) from None
        _write_json(context.config_path, merged)
    return {"config": merged}


def _save_bindings(context: ApiContext, payload: dict) -> dict:
    bindings = payload.get("bindings")
    if not isinstance(bindings, dict):
        raise ApiError(
            400,
            "bindings オブジェクトがありません",
            key="api.error.noBindings",
        )
    current = _read_json(context.keys_path)
    current.update(bindings)
    _write_json(context.keys_path, current)
    # The bridge reads the mapping when it starts, so the restart is a
    # separate action the user asks for.
    return {"bindings": current}


def _test_action(context: ApiContext, payload: dict) -> dict:
    button = str(payload.get("button") or "").strip()
    if not button:
        raise ApiError(
            400,
            "button が指定されていません",
            key="api.error.noButton",
        )
    keys = _read_json(context.keys_path)
    actions = (keys.get("button_bindings") or {}).get(button)
    if not actions:
        raise ApiError(
            400,
            f"{button} にマッピングがありません",
            key="api.error.noMapping",
            params={"button": button},
        )
    action = actions[0] if isinstance(actions, list) else actions
    if isinstance(action, dict) and action.get("type") == "preset_cycle":
        if context.cycle_preset is None:
            raise ApiError(
            503,
            "プロファイルの切り替えは利用できません",
            key="api.error.noPresetSwitch",
        )
        try:
            preset = context.cycle_preset()
        except Exception as exc:  # noqa: BLE001 - reported to the client
            raise ApiError(
            500,
            f"切り替えに失敗しました: {exc}",
            key="api.error.switchFailed",
            params={"error": exc},
        ) from None
        return {
            "summary": f"切换配置文件 -> {preset}",
            "action": action,
            "path": "",
        }
    if context.run_action is None:
        raise ApiError(
            503,
            "この操作は実行できません",
            key="api.error.notAvailable",
        )
    try:
        summary = context.run_action(actions)
    except ValueError as exc:
        raise ApiError(400, str(exc)) from None
    except OSError as exc:
        raise ApiError(
            500,
            f"実行に失敗しました: {exc}",
            key="api.error.runFailed",
            params={"error": exc},
        ) from None
    # The screen says what the key does, in the language of the user, so
    # the action itself is sent with the answer.
    from bridges.xiaomi.action_runner import app_path_of

    return {
        "summary": summary,
        "action": action if isinstance(action, dict) else {},
        "path": app_path_of(actions),
    }


def _set_autostart(context: ApiContext, payload: dict) -> dict:
    enabled = bool(payload.get("enabled"))
    command = context.autostart_command()
    try:
        stored = autostart_module.set_autostart(
            enabled,
            _executable_of(command),
            _arguments_of(command),
            context.autostart_value_name,
        )
    except OSError as exc:
        raise ApiError(
            500,
            f"自動起動の設定に失敗しました: {exc}",
            key="api.error.autostartFailed",
            params={"error": exc},
        ) from None
    return {"enabled": enabled, "command": stored}


def _executable_of(command: str) -> str:
    try:
        path, _arguments = autostart_module.parse_run_value(command)
    except ValueError:
        return ""
    return path


def _arguments_of(command: str) -> list[str]:
    try:
        _path, arguments = autostart_module.parse_run_value(command)
    except ValueError:
        return []
    return arguments


def _preset_list(context: ApiContext) -> list[str]:
    if context.available_presets is not None:
        return list(context.available_presets())
    keys = _read_json(context.keys_path)
    from bridges.xiaomi.xiaomi_config import available_preset_order

    return list(available_preset_order(keys))

def _switch_target(context: ApiContext, preset: str = "") -> dict:
    """Return the switch key setting of one profile.

    Every profile has its own setting.  Without a name the setting of the
    profile in use is returned.
    """

    from bridges.xiaomi.xiaomi_config import preset_switch_setting

    config = _read_json(context.config_path)
    profile = str(preset or "").strip() or str(config.get("active_preset") or "")
    setting = preset_switch_setting(config, profile)
    if not setting.get("target"):
        setting["target"] = str(config.get("active_preset") or "")
    return setting


def _set_switch_target(context: ApiContext, payload: dict) -> dict:
    """Store the switch key setting of one profile."""

    from bridges.xiaomi.xiaomi_config import apply_preset_switch_setting

    config = _read_json(context.config_path)
    profile = str(payload.get("preset") or "").strip() or str(
        config.get("active_preset") or ""
    )
    target = str(payload.get("target") or "").strip()
    launch = bool(payload.get("launch", False))
    if profile:
        apply_preset_switch_setting(config, profile, target, launch)
    else:
        # Without a profile the setting of the whole configuration is kept.
        if target:
            config["switch_target"] = target
        config["switch_launch"] = launch
    _write_json(context.config_path, config)
    return _switch_target(context, profile)


def _switch_targets(context: ApiContext) -> list[dict]:
    """Return the switch key setting of every profile."""

    from bridges.xiaomi.xiaomi_config import preset_switch_setting

    config = _read_json(context.config_path)
    keys = _read_json(context.keys_path)
    from bridges.xiaomi.xiaomi_config import available_preset_order

    presets = list(available_preset_order(keys))
    active = str(config.get("active_preset") or "")
    if active and active not in presets:
        presets.append(active)
    settings = []
    for preset in presets:
        setting = preset_switch_setting(config, preset)
        if not setting.get("target"):
            setting["target"] = active
        settings.append(setting)
    return settings


def _activate_preset(context: ApiContext, preset: str, launch: bool = False) -> dict:
    """Switch the profile and optionally start the application of the new one."""

    data = _activate_preset_only(context, preset)
    if launch and context.run_power_action is not None:
        try:
            data["launched"] = context.run_power_action()
        except Exception as exc:  # noqa: BLE001 - reported to the client
            raise ApiError(
            500,
            f"起動に失敗しました: {exc}",
            key="api.error.startFailed",
            params={"error": exc},
        ) from None
    return data


def _activate_preset_only(context: ApiContext, preset: str) -> dict:
    if context.apply_preset is None:
        raise ApiError(
            503,
            "プロファイルの切り替えは利用できません",
            key="api.error.noPresetSwitch",
        )
    try:
        applied = context.apply_preset(preset)
    except Exception as exc:  # noqa: BLE001 - reported to the client
        raise ApiError(
            500,
            f"プロファイルの切り替えに失敗しました: {exc}",
            key="api.error.presetSwitchFailed",
            params={"error": exc},
        ) from None
    return {"preset": applied, "presets": _preset_list(context)}


def _voice_devices(context: ApiContext) -> dict:
    """The recording devices the user can choose for the voice input."""

    from bridges.audio.audio_router import list_input_devices
    from bridges.xiaomi.xiaomi_config import voice_settings

    settings = voice_settings(_read_json(context.config_path))
    return {
        "devices": list_input_devices(),
        "source": settings.get("audio_source", "remote"),
        "device": settings.get("audio_device", ""),
    }


def _icon_settings(context: ApiContext) -> Path:
    """The file where the choice of the picture is kept."""

    from standalone import app_icon

    settings = context.extra.get("icon_settings")
    if isinstance(settings, Path):
        return settings
    return app_icon.choice_path()


def _icon_home(context: ApiContext) -> Path | None:
    """The folder where the icon of the program is kept."""

    home = context.extra.get("icon_home")
    if isinstance(home, Path):
        return home
    return None


def _icon_candidates(context: ApiContext) -> dict:
    """The pictures the user can pick, and the one that is in use."""

    from standalone import app_icon

    names = app_icon.candidate_names()
    current = app_icon.chosen_candidate(_icon_settings(context))
    return {
        "candidates": list(names),
        "current": current,
    }


def _icon_candidate_bytes(context: ApiContext, name: str) -> bytes:
    """The picture of one candidate, as the bytes of a PNG.

    The candidates are icon files, so the picture is made from the size
    that the browser shows.  The answer is a PNG, because every browser
    shows one.
    """

    import io

    from standalone import app_icon

    try:
        app_icon.candidate_picture(name)
    except ValueError:
        raise ApiError(
            404,
            "アイコンが見つかりません",
            key="api.error.noSuchIcon",
        ) from None
    picture = app_icon.draw_the_candidate(name, 128)
    if picture is None:
        raise ApiError(
            404,
            "アイコンが見つかりません",
            key="api.error.noSuchIcon",
        )
    buffer = io.BytesIO()
    picture.save(buffer, format="PNG")
    return buffer.getvalue()


def _choose_icon(context: ApiContext, payload: dict) -> dict:
    """Keep the picture that the user picked, and show it right away."""

    from standalone import app_icon
    from standalone import desktop_icon

    name = str(payload.get("candidate", ""))
    try:
        app_icon.choose_candidate(name, _icon_settings(context))
    except ValueError:
        raise ApiError(
            400,
            "アイコンが見つかりません",
            key="api.error.noSuchIcon",
        ) from None

    # The tray and the window of the program show this file, so it has
    # to carry the picture that was picked.
    try:
        app_icon.write_the_live_icon(
            _icon_settings(context), home=_icon_home(context)
        )
    except OSError as exc:
        print(f"ICON the icon was not written: {exc}", flush=True)

    # The shortcut of the desktop shows the icon file beside the
    # program, so it has to carry the picture as well.
    desktop_icon.refresh_the_desktop_icon(_icon_settings(context))

    # The tray and the window of the program show the picture as well.
    try:
        context.refresh_icon()
    except Exception as exc:  # noqa: BLE001 - the picture is a bonus
        print(f"ICON the picture could not be shown: {exc}", flush=True)
    return {"current": name, "candidates": list(app_icon.candidate_names())}


def _window_of_a_place(payload: dict) -> dict:
    """Tell the window that is at a place of the screen.

    The click goes to the window that is in front, so the window of the
    place is looked up and remembered with the click.
    """

    from standalone.screen_capture import window_at

    try:
        x = int(payload.get("x"))
        y = int(payload.get("y"))
    except (TypeError, ValueError):
        raise ApiError(
            400,
            "座標が正しくありません",
            key="api.error.badPoint",
        ) from None
    try:
        return window_at(x, y)
    except Exception as exc:  # noqa: BLE001 - the answer is a name
        return {
            "window_class": "",
            "window_title": "",
            "error": f"{type(exc).__name__}: {exc}",
        }


def _show_marker(context: ApiContext, payload: dict) -> dict:
    """Show the point of a click on the screen."""

    import threading

    from standalone.screen_marker import show_marker
    try:
        x = int(payload.get("x"))
        y = int(payload.get("y"))
    except (TypeError, ValueError):
        raise ApiError(
            400,
            "座標が正しくありません",
            key="api.error.badPoint",
        ) from None

    def run() -> None:
        try:
            show_marker(x, y)
        except Exception as exc:  # noqa: BLE001 - the marker is a help
            import traceback

            traceback.print_exc()

    # The marker stays a moment, so the answer comes right away.
    threading.Thread(target=run, name="mivibe-marker", daemon=True).start()
    return {"x": x, "y": y, "shown": True}


def _follow_foreground(context: ApiContext) -> dict:
    detector = context.foreground_app or detect_foreground
    app = detector()
    if app is None:
        raise ApiError(
            503,
            "フォアグラウンドのアプリを取得できませんでした",
            key="api.error.noForeground",
        )
    from bridges.xiaomi.xiaomi_config import preset_process_map

    config = _read_json(context.config_path)
    profile = profile_for_process(app.process, preset_process_map(config))
    data = {
        "process": app.process,
        "title": app.title,
        "executable": app.executable,
        "profile": profile,
        "presets": _preset_list(context),
    }
    if profile and context.apply_preset is not None:
        try:
            data["profile"] = context.apply_preset(profile)
        except Exception:  # noqa: BLE001 - the report still shows the match
            pass
    return data

def _process_map(context: ApiContext) -> list[dict]:
    """Return the applications that have a profile of their own."""

    from bridges.xiaomi.xiaomi_config import preset_process_map

    config = _read_json(context.config_path)
    mapping = preset_process_map(config)
    names = _preset_names(_read_json(context.keys_path))
    rows = []
    for process, profile in mapping.items():
        profile_id = str(profile or "")
        if not profile_id:
            continue
        rows.append(
            {
                "process": str(process),
                "profile": profile_id,
                "name": names.get(profile_id, profile_id),
            }
        )
    return rows


def _preset_names(keys: dict) -> dict:
    """Return the name that every profile shows.

    The factory knows the name of its profiles, and the user can name the
    profiles of their own.
    """

    from bridges.xiaomi.xiaomi_config import PRESET_NAMES

    names: dict[str, str] = dict(PRESET_NAMES)
    definitions = keys.get("custom_presets")
    if isinstance(definitions, dict):
        for preset_id, details in definitions.items():
            if isinstance(details, dict):
                names[str(preset_id)] = str(details.get("name") or preset_id)
    return names


def _set_process_map(context: ApiContext, payload: dict) -> dict:
    """Store the profile of an application, or remove it."""

    config = _read_json(context.config_path)
    mapping = config.get("preset_process_map")
    mapping = dict(mapping) if isinstance(mapping, dict) else {}
    process = str(payload.get("process") or "").strip()
    profile = str(payload.get("profile") or "").strip()
    if process and profile:
        mapping[process] = profile
    elif process:
        mapping.pop(process, None)
    config["preset_process_map"] = mapping
    _write_json(context.config_path, config)
    return {"processes": _process_map(context)}


def _set_follow_foreground(context: ApiContext, payload: dict) -> dict:
    """Switch the profile with the application in front, or not."""

    config = _read_json(context.config_path)
    config["preset_follow_foreground"] = bool(payload.get("enabled"))
    _write_json(context.config_path, config)
    return {
        "enabled": bool(config["preset_follow_foreground"]),
        "processes": _process_map(context),
    }


def _add_foreground_process(context: ApiContext, payload: dict) -> dict:
    """Give the application in front the profile that the user names."""

    detector = context.foreground_app or detect_foreground
    app = detector()
    if app is None:
        raise ApiError(
            503,
            "フォアグラウンドのアプリを取得できませんでした",
            key="api.error.noForeground",
        )
    process = str(app.process or "").strip()
    if not process:
        raise ApiError(
            503,
            "フォアグラウンドのアプリが不明です",
            key="api.error.unknownForeground",
        )
    profile = str(payload.get("profile") or "").strip()
    if not profile:
        raise ApiError(
            400,
            "プリセットが指定されていません",
            key="api.error.noPreset",
        )
    config = _read_json(context.config_path)
    mapping = config.get("preset_process_map")
    mapping = dict(mapping) if isinstance(mapping, dict) else {}
    mapping[process] = profile
    config["preset_process_map"] = mapping
    _write_json(context.config_path, config)
    return {
        "process": process,
        "title": str(app.title or ""),
        "profile": profile,
        "processes": _process_map(context),
    }


def _custom_preset_payload(keys: dict) -> list[dict]:
    """Return the custom profiles with their display names."""

    custom = keys.get("custom_presets")
    if not isinstance(custom, dict):
        return []
    return [
        {"id": preset_id, "name": str((details or {}).get("name") or preset_id)}
        for preset_id, details in custom.items()
        if isinstance(details, dict)
    ]
def _capture_screen_point(context: ApiContext, payload: dict) -> dict:
    """Wait for a click and return the position of the pointer.

    The settings window is put away while the user clicks, so the click
    lands on the program the user wants and not on the window of the
    program.  The time that is left is shown on the screen, and the
    window comes back when the point is known.
    """

    timeout = payload.get("timeout", screen_capture.DEFAULT_TIMEOUT_S)
    try:
        timeout = float(timeout)
    except (TypeError, ValueError):
        timeout = screen_capture.DEFAULT_TIMEOUT_S
    timeout = max(1.0, min(30.0, timeout))

    # The window goes away first, so the click does not land on it.
    try:
        context.set_window_visible(False)
    except Exception as exc:  # noqa: BLE001 - the capture is the answer
        print(f"CAPTURE the window could not be put away: {exc}", flush=True)
    try:
        return screen_capture.capture_click_position_with_countdown(
            timeout=timeout,
            overlay=context.capture_overlay,
            instruction=str(payload.get("instruction", "")),
        )
    except OSError as exc:
        raise ApiError(
            500,
            f"画面座標を取得できませんでした: {exc}",
            key="api.error.noScreenPoint",
            params={"error": exc},
        ) from None
    finally:
        # The window comes back, even when the capture failed.
        try:
            context.set_window_visible(True)
        except Exception as exc:  # noqa: BLE001 - the window is a must
            print(f"CAPTURE the window could not be shown: {exc}", flush=True)


def _restart_bridge(context: ApiContext) -> int | None:
    """Let the bridge pick up a new configuration right away."""

    if context.restart_bridge is None:
        return None
    try:
        return int(context.restart_bridge())
    except Exception as exc:  # noqa: BLE001 - the save already succeeded
        print(f"bridge restart after the save failed: {exc}", flush=True)
        return None


def _create_preset(context: ApiContext, name: str) -> dict:
    import uuid

    clean = str(name or "").strip()
    if not clean:
        raise ApiError(
            400,
            "プロファイル名を入力してください",
            key="api.error.noProfileName",
        )
    if len(clean) > 20:
        raise ApiError(
            400,
            "プロファイル名は 20 文字以内にしてください",
            key="api.error.profileNameTooLong",
        )

    keys = _read_json(context.keys_path)
    custom = keys.get("custom_presets")
    if not isinstance(custom, dict):
        custom = {}
        keys["custom_presets"] = custom
    existing = {
        str((details or {}).get("name", "")).casefold()
        for details in custom.values()
        if isinstance(details, dict)
    }
    if clean.casefold() in existing:
        raise ApiError(
            400,
            "同名のプロファイルが既にあります",
            key="api.error.profileExists",
        )

    config = _read_json(context.config_path)
    preset_id = f"custom_{uuid.uuid4().hex[:12]}"
    custom[preset_id] = {
        "name": clean,
        "voice_hotkey": str(config.get("voice_hotkey", "")),
        "voice_trigger_mode": str(config.get("voice_trigger_mode", "hold")),
        "voice_shortcut_enabled": bool(config.get("voice_shortcut_enabled", True)),
        "button_bindings": copy.deepcopy(keys.get("button_bindings") or {}),
    }
    profiles = keys.setdefault("preset_bindings", {})
    if isinstance(profiles, dict):
        profiles[preset_id] = copy.deepcopy(keys.get("button_bindings") or {})
    # An old schema would make the next load drop the custom profiles again.
    from bridges.xiaomi.xiaomi_config import (
        MAPPING_SCHEMA_VERSION,
        available_preset_order,
    )

    keys["mapping_schema_version"] = MAPPING_SCHEMA_VERSION
    _write_json(context.keys_path, keys)
    order = available_preset_order(keys)
    active = str(config.get("active_preset") or "")
    if not active or active not in order:
        config["active_preset"] = preset_id
        _write_json(context.config_path, config)
    return {"id": preset_id, "name": clean, "presets": _custom_preset_payload(keys)}


def _rename_preset(context: ApiContext, preset: str, name: str) -> dict:
    clean = str(name or "").strip()
    if not clean:
        raise ApiError(
            400,
            "プロファイル名を入力してください",
            key="api.error.noProfileName",
        )
    keys = _read_json(context.keys_path)
    custom = keys.get("custom_presets")
    if not isinstance(custom, dict) or preset not in custom:
        raise ApiError(
            404,
            "カスタムプロファイルが見つかりません",
            key="api.error.noCustomProfile",
        )
    custom[preset]["name"] = clean
    _write_json(context.keys_path, keys)
    return {"id": preset, "name": clean, "presets": _custom_preset_payload(keys)}


def _delete_preset(context: ApiContext, preset: str) -> dict:
    keys = _read_json(context.keys_path)
    custom = keys.get("custom_presets")
    if not isinstance(custom, dict) or preset not in custom:
        raise ApiError(
            404,
            "カスタムプロファイルが見つかりません",
            key="api.error.noCustomProfile",
        )
    custom.pop(preset, None)
    profiles = keys.get("preset_bindings")
    if isinstance(profiles, dict):
        profiles.pop(preset, None)
    config = _read_json(context.config_path)
    if str(config.get("active_preset", "")) == preset:
        # The deleted preset was in use, so the program goes back to
        # the one that is always there.
        config["active_preset"] = "obsidian"
        _write_json(context.config_path, config)
    _write_json(context.keys_path, keys)
    return {"id": preset, "presets": _custom_preset_payload(keys)}

def _clear_preset_keys(context: ApiContext, preset: str) -> dict:
    """Clear the keys that are saved for a profile.

    Every profile keeps its own keys, so they can be cleared one
    profile at a time.  The profile in use is cleared as well, so the
    keys that are sent are the new ones.
    """

    keys = _read_json(context.keys_path)
    profiles = keys.get("preset_bindings")
    if not isinstance(profiles, dict) or preset not in profiles:
        raise ApiError(
            404,
            "カスタムプロファイルが見つかりません",
            key="api.error.noCustomProfile",
        )
    profiles[preset] = {}
    config = _read_json(context.config_path)
    if str(config.get("active_preset", "")) == preset:
        keys["button_bindings"] = {}
    _write_json(context.keys_path, keys)
    return {"id": preset, "presets": _custom_preset_payload(keys)}


def _delete_all_presets(context: ApiContext) -> dict:
    """Remove every preset (factory and custom) from the preset list."""

    from bridges.xiaomi.xiaomi_config import MAPPING_SCHEMA_VERSION, PRESET_ORDER

    keys = _read_json(context.keys_path)
    keys["custom_presets"] = {}
    keys["preset_bindings"] = {}
    keys["button_bindings"] = {}
    keys["default_preset_bindings"] = {}
    keys["hidden_presets"] = list(PRESET_ORDER)
    keys["mapping_schema_version"] = MAPPING_SCHEMA_VERSION
    _write_json(context.keys_path, keys)

    config = _read_json(context.config_path)
    config["active_preset"] = ""
    config["startup_profile"] = ""
    config["switch_targets"] = {}
    config["preset_process_map"] = {}
    config["preset_process_map_cleared"] = True
    _write_json(context.config_path, config)
    return {"presets": [], "custom": [], "count": 0}


def _restore_default_presets(context: ApiContext) -> dict:
    """Restore the factory bundled presets (Obsidian, Music, IE)."""

    from bridges.xiaomi.xiaomi_config import (
        MAPPING_SCHEMA_VERSION,
        PRESET_ORDER,
        available_preset_order,
        preset_button_bindings,
    )

    keys = _read_json(context.keys_path)
    keys["hidden_presets"] = []
    profiles = keys.get("preset_bindings")
    if not isinstance(profiles, dict):
        profiles = {}
    for preset in PRESET_ORDER:
        if not isinstance(profiles.get(preset), dict) or not profiles.get(preset):
            profiles[preset] = preset_button_bindings(preset)
    keys["preset_bindings"] = profiles
    keys["mapping_schema_version"] = MAPPING_SCHEMA_VERSION

    config = _read_json(context.config_path)
    config.pop("preset_process_map_cleared", None)
    order = available_preset_order(keys)
    active = str(config.get("active_preset") or "")
    if not active or active not in order:
        active = PRESET_ORDER[0]
        config["active_preset"] = active
    if not isinstance(keys.get("button_bindings"), dict) or not keys.get("button_bindings"):
        keys["button_bindings"] = copy.deepcopy(profiles.get(active, {}))
    _write_json(context.keys_path, keys)
    _write_json(context.config_path, config)
    return {"presets": list(order), "active": active, "count": len(PRESET_ORDER)}


def _save_presets_as_the_defaults(context: ApiContext) -> dict:
    """Keep the profiles that are in use now as the defaults.

    Every profile that is saved becomes the one that a new profile
    starts from, so the work of the user is not lost.
    """

    from bridges.xiaomi.xiaomi_config import save_profiles_as_the_defaults

    keys = _read_json(context.keys_path)
    kept = save_profiles_as_the_defaults(keys)
    _write_json(context.keys_path, keys)
    return {"presets": sorted(kept), "count": len(kept)}


def _event_stream(context: ApiContext):
    """Stream the notices of the bridge to the window (server sent events)."""

    hub = context.events
    if hub is None:
        return
    channel = hub.subscribe()
    try:
        yield "retry: 1000\n\n"
        while True:
            try:
                event = channel.get(timeout=1.0)
            except queue.Empty:
                yield ": keep alive\n\n"
                continue
            yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
    finally:
        hub.unsubscribe(channel)


def _check_origin(request) -> None:
    """Refuse a request that comes from another site.

    The API listens on the loopback interface, so any page in the browser
    could reach it.  A browser sends the origin of the page with a request
    that changes something, so a foreign origin is refused.
    """

    origin = str(request.headers.get("Origin") or "").strip()
    if not origin or origin == "null":
        return
    try:
        hostname = urllib.parse.urlparse(origin).hostname or ""
    except ValueError:
        raise ApiError(
            403,
            "このリクエストは許可されていません",
            key="api.error.notAllowed",
        ) from None
    if hostname in {"127.0.0.1", "localhost", "::1"}:
        return
    raise ApiError(
            403,
            "このリクエストは許可されていません",
            key="api.error.notAllowed",
        )


def _glass_interfaces() -> dict:
    """The network cards of this machine, so the user can pick one.

    A machine with two network cards has to say which one is used for
    the glasses and which one for the home network, so the names are
    given here.
    """

    from standalone.network_interfaces import list_interfaces

    return {"interfaces": list_interfaces()}


def _glass_schema() -> dict:
    """The shape of the settings of the glasses."""

    from standalone import glass_bridge

    return glass_bridge.read_schema()


def _glass_settings() -> tuple[dict, str]:
    """The settings of the AI glasses and the folder of their pictures.

    Every screen of the glasses needs the same two, so they are read
    here once.
    """

    from standalone import glass_bridge

    config = glass_bridge.read_config()
    return config, str(glass_bridge.captures_dir(config))


def _glass_config() -> dict:
    """The settings of the AI glasses."""

    config, captures_dir = _glass_settings()
    return {
        "config": config,
        "captures_dir": captures_dir,
        "available": bool(config),
    }


def _glass_save_config(payload: dict) -> dict:
    """Write the settings of the AI glasses."""

    from standalone import glass_bridge

    changes = payload.get("config")
    if not isinstance(changes, dict):
        raise ApiError(
            400,
            "設定がありません",
            key="api.error.noConfig",
        )
    config = glass_bridge.write_config(changes)
    if isinstance(config, dict) and config.get("error"):
        # 橋が断った（検証に合わない値など）。成功にしてはいけない。
        # 成功にすると、画面は空の設定を描き、保存できたと言ってしまう。
        raise ApiError(
            400,
            str(config.get("error")),
            key="api.error.glassConfigRefused",
        )
    return {"config": config, "available": bool(config)}


def _glass_captures() -> dict:
    """The pictures of the AI glasses."""

    from standalone import glass_bridge

    config, captures_dir = _glass_settings()
    return {
        "captures": glass_bridge.list_captures(config),
        "captures_dir": captures_dir,
    }


def _glass_captures_query(payload: dict) -> dict:
    """The pictures the user asked for."""

    from standalone import glass_bridge

    config, captures_dir = _glass_settings()
    everything = glass_bridge.list_captures(config)
    kept = glass_bridge.filter_captures(
        everything,
        kind=str(payload.get("kind") or ""),
        date_from=str(payload.get("date_from") or ""),
        date_to=str(payload.get("date_to") or ""),
        order=str(payload.get("order") or "newest"),
    )
    kinds: dict[str, int] = {}
    for entry in everything:
        name = str(entry.get("kind") or "")
        if name:
            kinds[name] = kinds.get(name, 0) + 1
    return {
        "captures": kept,
        "total": len(everything),
        "shown": len(kept),
        "kinds": kinds,
        "captures_dir": captures_dir,
    }


def _glass_captures_delete(payload: dict) -> dict:
    """Delete many pictures at once."""

    from standalone import glass_bridge

    names = payload.get("names")
    if not isinstance(names, list):
        raise ApiError(
            400,
            "名前の一覧がありません",
            key="api.error.noNameList",
        )
    deleted, missing = glass_bridge.delete_captures([str(item) for item in names])
    return {"deleted": deleted, "missing": missing}


def _glass_capture_save(context: ApiContext, payload: dict) -> dict:
    """Write one picture where the user wants it."""

    name = str(payload.get("name") or "").strip()
    if not name:
        raise ApiError(
            400,
            "画像の名前がありません",
            key="api.error.noPictureName",
        )
    path = context.save_picture(name)
    return {"path": path}


def _glass_wifi_connect(connect: bool) -> dict:
    """The Wi-Fi of the glasses is opened and joined, or left.

    The glasses are reached over Bluetooth, and their pictures come over
    Wi-Fi.  So the screen has a button that opens that Wi-Fi.
    """

    from standalone import glass_bridge

    if connect:
        answer = glass_bridge.connect_glasses_wifi()
    else:
        answer = glass_bridge.disconnect_glasses_wifi()
    return {
        "ok": bool(answer.get("ok")),
        "ssid": str(answer.get("ssid") or ""),
        "interface": str(answer.get("interface") or ""),
        "host": str(answer.get("host") or ""),
        "error": str(answer.get("error") or ""),
    }


def _wifi_status(watch: bool = False, force: bool = False) -> dict:
    """The state of the Wi-Fi of the glasses and of this machine.

    The picture of the glasses comes over Wi-Fi, so the state of both
    Wi-Fis tells whether it can come.

    A watched state tells the bridge that the screen is open, so the
    bridge asks the glasses again soon.  Without it the screen would
    say "not connected" while the glasses are in fact there.

    A forced state asks the glasses right away, and waits for the
    answer.  That is what the "check now" button wants.
    """

    from standalone import glass_bridge
    from standalone import wifi_status

    cards = wifi_status.wifi_interfaces()
    glasses = glass_bridge.wifi_state(force=force, watch=watch)
    return {
        "cards": cards,
        "glasses": glasses,
        "glasses_connected": bool(glasses.get("connected")),
    }


def _chat_history_path(context: "ApiContext") -> Path:
    """Where the talk with the glasses is kept."""

    return context.config_path.parent / "glass_chat_history.jsonl"


def _remember_the_talk(context: "ApiContext", entries: list[dict]) -> None:
    """Write the talk down, so the screen can show it again.

    A history that cannot be written must not stop the talk, so the
    failure is only logged.
    """

    path = _chat_history_path(context)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as stream:
            for entry in entries:
                stream.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError as exc:  # noqa: BLE001 - the talk is what matters
        _log_traceback()
        del exc


def _read_the_talk(context: "ApiContext", limit: int = 500) -> list[dict]:
    """The last words of the talk, oldest first."""

    path = _chat_history_path(context)
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    kept: list[dict] = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            # 壊れた行は飛ばす。履歴のために会話を止めない。
            continue
        if isinstance(entry, dict) and (entry.get("text") is not None or entry.get("image")):
            kept.append(entry)
    if limit > 0:
        kept = kept[-limit:]
    return kept


def _clear_the_talk(context: "ApiContext") -> None:
    """Throw the talk away."""

    try:
        _chat_history_path(context).unlink(missing_ok=True)
    except OSError:
        pass


def _glass_chat_append(payload: dict, context: "ApiContext") -> dict:
    """Append a Live/Wakeup/Vision turn into the single unified chat history."""

    role = str(payload.get("role") or "assistant").strip()
    if role not in ("user", "assistant"):
        raise ApiError(400, "不正な role です", key="api.error.invalidRole")
    text = str(payload.get("text") or "")
    image = str(payload.get("image") or "").strip()
    if not text.strip() and not image:
        raise ApiError(400, "メッセージか画像がありません", key="api.error.noChatMessage")
    entry: dict = {
        "role": role,
        "text": text,
        "image": image,
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    for key in ("mode", "trigger", "model", "capture_name"):
        val = payload.get(key)
        if val is not None and str(val).strip():
            entry[key] = str(val).strip()
    if payload.get("cost_usd") is not None:
        try:
            entry["cost_usd"] = round(max(0.0, float(payload["cost_usd"])), 6)
        except (TypeError, ValueError):
            pass
    _remember_the_talk(context, [entry])
    return {"saved": True, "entry": entry}


def _glass_chat(payload: dict, context: "ApiContext | None" = None) -> dict:
    """The talk with the agent, with the picture of the glasses if there is one.

    The bridge asks the agent and can speak the answer, so the program
    only asks the bridge.
    """

    from standalone import glass_bridge

    message = str(payload.get("message") or "").strip()
    image = str(payload.get("image") or "").strip()
    speak = bool(payload.get("speak"))
    if not message and not image:
        raise ApiError(
            400,
            "メッセージか画像がありません",
            key="api.error.noChatMessage",
        )
    answer = glass_bridge.try_glass(
        "/chat",
        {"message": message, "image": image, "speak": speak},
        timeout=180.0,
    )
    if not isinstance(answer, dict) or not answer:
        raise ApiError(
            502,
            "AIグラスのブリッジが答えません（起動していますか）",
            key="api.error.bridgeOffline",
        )
    if context is not None:
        at = time.strftime("%Y-%m-%d %H:%M:%S")
        mode = "vision" if image else "text"
        entries = []
        if message or image:
            entries.append({"role": "user", "text": message, "image": image, "mode": mode, "trigger": "manual", "at": at})
        said = str(answer.get("answer") or "")
        if said:
            entries.append(
                {
                    "role": "assistant",
                    "text": said,
                    "mode": mode,
                    "trigger": "manual",
                    "spoken": bool(answer.get("spoken")),
                    "at": at,
                }
            )
        if entries:
            _remember_the_talk(context, entries)
    return answer


def _glass_voice(payload: dict, context: "ApiContext | None" = None) -> dict:
    """The voice of the glasses becomes words.

    The glasses send their microphone as Opus packets over BLE.  The
    bridge of the glasses takes that voice and makes words of it, so
    the program only asks the bridge.
    """

    from standalone import glass_bridge

    try:
        seconds = float(payload.get("seconds") or 6.0)
    except (TypeError, ValueError):
        seconds = 6.0
    seconds = max(1.0, min(60.0, seconds))
    chat = bool(payload.get("chat"))
    speak = bool(payload.get("speak"))

    answer = glass_bridge.try_glass(
        "/voice",
        {"seconds": seconds, "chat": chat, "speak": speak},
        timeout=180.0,
    )
    if not isinstance(answer, dict) or not answer:
        return {
            "ok": False,
            "error": "the bridge of the glasses did not answer",
            "text": "",
        }
    if context is not None:
        at = time.strftime("%Y-%m-%d %H:%M:%S")
        entries = []
        heard = str(answer.get("text") or "").strip()
        if heard:
            entries.append({"role": "user", "text": heard, "image": "", "mode": "voice", "trigger": "manual", "at": at})
        said = str(answer.get("answer") or "").strip()
        if said:
            entries.append(
                {
                    "role": "assistant",
                    "text": said,
                    "mode": "voice",
                    "trigger": "manual",
                    "spoken": bool(answer.get("spoken")),
                    "at": at,
                }
            )
        if entries:
            _remember_the_talk(context, entries)
    return answer


def _glass_try(way: str, payload: dict) -> dict:
    """Try one thing of the glasses, and say what happened.

    The bridge of the glasses is what takes the picture and what asks
    the agent.  The screen only asks the bridge, so the program does not
    need to know how the glasses work.
    """

    from standalone import glass_bridge

    if way == "ble":
        path = "/capture/ble"
    elif way == "wifi":
        path = "/capture/wifi"
    else:
        path = "/agent/ask"

    answer = glass_bridge.try_glass(path, payload=payload)
    if not isinstance(answer, dict) or not answer:
        return {
            "ok": False,
            "name": "",
            "answer": "",
            "error": "AIグラスのブリッジが答えません（起動していますか）",
        }
    return {
        "ok": bool(answer.get("ok", True)),
        "name": str(answer.get("name") or ""),
        "answer": str(answer.get("answer") or ""),
        "seconds": answer.get("seconds"),
        "error": str(answer.get("error") or ""),
    }


def _glass_agent_test() -> dict:
    """Try the program of the LLM of the glasses once."""

    from standalone import glass_bridge

    answer = glass_bridge.test_agent()
    if not answer:
        # The bridge of the glasses does not answer, so the test cannot
        # be made.  It says so, instead of looking like a success.
        return {
            "cli": "",
            "found": False,
            "answer": "",
            "seconds": 0.0,
            "model": "",
            "error": "AIグラスのブリッジが答えません（起動していますか）",
        }
    return answer


def _wants_the_full_picture(raw_path: str) -> bool:
    """Whether the real picture is asked for, and not the small one."""

    query = urllib.parse.parse_qs(urllib.parse.urlparse(raw_path).query)
    for name in ("full", "original"):
        for value in query.get(name, []):
            if value.casefold() in ("1", "true", "yes", "full", "original"):
                return True
    return False


def _glass_capture_bytes(name: str) -> bytes | None:
    """A small picture of the AI glasses."""

    from standalone import glass_bridge

    return glass_bridge.thumbnail(name)


def _log_traceback() -> None:
    """Write the traceback where the output of the process goes.

    The application can run without a console, so the standard error can
    be missing.  The traceback must not raise a second error.
    """

    try:
        traceback.print_exc()
    except Exception:  # noqa: BLE001 - the traceback is a help, not a must
        pass


def handle_request(request, context: ApiContext) -> tuple[int, bytes]:
    """Serve one API request and return the status code and payload."""

    path = request.path.split("?", 1)[0]
    method = request.command.upper()

    try:
        if method == "POST":
            _check_origin(request)
        if path == "/api/state" and method == "GET":
            payload = {"ok": True, "data": build_state(context)}
        elif path == "/api/doctor" and method == "GET":
            # The report that is kept is used, so the answer comes at
            # once.  The user can ask for the checks to be done again.
            query = urllib.parse.parse_qs(urllib.parse.urlparse(request.path).query)
            refresh = query.get("refresh", ["0"])[0] in {"1", "true", "yes"}
            payload = {"ok": True, "data": context.doctor.payload(refresh=refresh)}
        elif path == "/api/system/bluetooth-settings" and method == "POST":
            payload = {"ok": True, "data": _open_bluetooth_settings()}
        elif path == "/api/preset/activate" and method == "POST":
            body = _read_body(request)
            payload = {
                "ok": True,
                "data": _activate_preset(
                    context,
                    str(body.get("preset") or ""),
                    bool(body.get("launch")),
                ),
            }
        elif path == "/api/glass/config" and method == "GET":
            payload = {"ok": True, "data": _glass_config()}
        elif path == "/api/glass/schema" and method == "GET":
            payload = {"ok": True, "data": _glass_schema()}
        elif path == "/api/glass/interfaces" and method == "GET":
            payload = {"ok": True, "data": _glass_interfaces()}
        elif path == "/api/glass/config" and method == "POST":
            payload = {"ok": True, "data": _glass_save_config(_read_body(request))}
        elif path == "/api/glass/captures" and method == "GET":
            payload = {"ok": True, "data": _glass_captures()}
        elif path == "/api/glass/captures/query" and method == "POST":
            payload = {
                "ok": True,
                "data": _glass_captures_query(_read_body(request)),
            }
        elif path == "/api/glass/captures/delete" and method == "POST":
            payload = {
                "ok": True,
                "data": _glass_captures_delete(_read_body(request)),
            }
        elif path == "/api/wifi/status" and method == "GET":
            # クエリは「その名前」だけを見る。文字列の途中にある
            # "watch=1" にも反応してはいけない。
            query = urllib.parse.parse_qs(
                urllib.parse.urlparse(request.path or "").query
            )
            payload = {
                "ok": True,
                "data": _wifi_status(
                    watch="1" in query.get("watch", []),
                    force="1" in query.get("force", []),
                ),
            }
        elif path == "/api/glass/wifi/connect" and method == "POST":
            payload = {
                "ok": True,
                "data": _glass_wifi_connect(True),
            }
        elif path == "/api/glass/wifi/disconnect" and method == "POST":
            payload = {
                "ok": True,
                "data": _glass_wifi_connect(False),
            }
        elif path == "/api/glass/chat" and method == "POST":
            payload = {"ok": True, "data": _glass_chat(_read_body(request), context)}
        elif path == "/api/glass/voice" and method == "POST":
            payload = {"ok": True, "data": _glass_voice(_read_body(request), context)}
        elif path == "/api/glass/chat/history" and method == "GET":
            payload = {"ok": True, "data": {"messages": _read_the_talk(context)}}
        elif path == "/api/glass/chat/clear" and method == "POST":
            _clear_the_talk(context)
            payload = {"ok": True, "data": {"cleared": True}}
        elif path == "/api/glass/chat/append" and method == "POST":
            payload = {"ok": True, "data": _glass_chat_append(_read_body(request), context)}
        elif path == "/api/glass/live/status" and method == "GET":
            from standalone import glass_bridge

            payload = {"ok": True, "data": glass_bridge.live_status()}
        elif path == "/api/glass/live/usage" and method == "GET":
            from standalone import glass_bridge

            payload = {"ok": True, "data": glass_bridge.live_usage()}
        elif path == "/api/glass/live/wakeup" and method == "POST":
            from standalone import glass_bridge

            body = _read_body(request)
            payload = {"ok": True, "data": glass_bridge.wakeup_toggle(bool(body.get("enabled")))}
        elif path == "/api/glass/live/test" and method == "POST":
            from standalone import glass_bridge

            payload = {"ok": True, "data": glass_bridge.live_test()}
        elif path == "/api/glass/live/audio-devices" and method == "GET":
            from standalone import glass_bridge

            payload = {"ok": True, "data": glass_bridge.live_audio_devices()}
        elif path == "/api/glass/live/start" and method == "POST":
            from standalone import glass_bridge

            body = _read_body(request)
            trigger = str(body.get("trigger") or "auto_connect")
            payload = {"ok": True, "data": glass_bridge.live_start(trigger=trigger)}
        elif path == "/api/glass/live/stop" and method == "POST":
            from standalone import glass_bridge

            payload = {"ok": True, "data": glass_bridge.live_stop()}
        elif path == "/api/glass/live/reconnect" and method == "POST":
            from standalone import glass_bridge

            payload = {"ok": True, "data": glass_bridge.live_reconnect()}
        elif path == "/api/glass/refresh" and method == "POST":
            payload = {"ok": True, "data": context.refresh_glasses()}
        elif path == "/api/glass/agent/test" and method == "POST":
            payload = {
                "ok": True,
                "data": _glass_agent_test(),
            }
        elif path == "/api/glass/capture/ble" and method == "POST":
            payload = {
                "ok": True,
                "data": _glass_try("ble", _read_body(request)),
            }
        elif path == "/api/glass/capture/wifi" and method == "POST":
            payload = {
                "ok": True,
                "data": _glass_try("wifi", _read_body(request)),
            }
        elif path == "/api/glass/agent/ask" and method == "POST":
            payload = {
                "ok": True,
                "data": _glass_try("agent", _read_body(request)),
            }
        elif path == "/api/glass/captures/save" and method == "POST":
            payload = {
                "ok": True,
                "data": _glass_capture_save(context, _read_body(request)),
            }
        elif path.startswith("/api/glass/captures/") and method == "GET":
            from standalone import glass_bridge

            name = path[len("/api/glass/captures/") :]
            if _wants_the_full_picture(request.path):
                data = glass_bridge.full_picture(name)
            else:
                data = _glass_capture_bytes(name)
            if data is None:
                raise ApiError(
            404,
            "画像が見つかりません",
            key="api.error.noSuchPicture",
        )
            return 200, data
        elif path.startswith("/api/glass/captures/") and method == "DELETE":
            from standalone import glass_bridge

            name = path[len("/api/glass/captures/") :]
            if not glass_bridge.delete_capture(name):
                raise ApiError(
            404,
            "画像を消せませんでした",
            key="api.error.pictureNotDeleted",
        )
            payload = {"ok": True, "data": {"name": name, "deleted": True}}
        elif path == "/api/screen/marker" and method == "POST":
            payload = {"ok": True, "data": _show_marker(context, _read_body(request))}
        elif path == "/api/screen/capture" and method == "POST":
            payload = {"ok": True, "data": _capture_screen_point(context, _read_body(request))}
        elif path == "/api/screen/window" and method == "POST":
            payload = {"ok": True, "data": _window_of_a_place(_read_body(request))}
        elif path == "/api/voice/devices" and method == "GET":
            payload = {"ok": True, "data": _voice_devices(context)}
        elif path == "/api/icon/candidates" and method == "GET":
            payload = {"ok": True, "data": _icon_candidates(context)}
        elif path.startswith("/api/icon/candidate/") and method == "GET":
            name = path[len("/api/icon/candidate/") :]
            return 200, _icon_candidate_bytes(context, name)
        elif path == "/api/icon/choose" and method == "POST":
            payload = {
                "ok": True,
                "data": _choose_icon(context, _read_body(request)),
            }
        elif path == "/api/switch-target" and method == "GET":
            active = _switch_target(context)
            payload = {
                "ok": True,
                "data": {
                    "target": active.get("target", ""),
                    "launch": bool(active.get("launch", False)),
                    "preset": active.get("preset", ""),
                    "presets": _switch_targets(context),
                },
            }
        elif path == "/api/switch-target" and method == "POST":
            payload = {"ok": True, "data": _set_switch_target(context, _read_body(request))}
        elif path == "/api/lastkeys" and method == "GET":
            keys = context.recent_keys() if context.recent_keys else []
            payload = {"ok": True, "data": {"keys": keys}}
        elif path == "/api/logs/empty" and method == "POST":
            payload = {
                "ok": True,
                "data": _clear_log(context, _read_body(request)),
            }
        elif path == "/api/foreground" and method == "GET":
            payload = {"ok": True, "data": _follow_foreground(context)}
        elif path == "/api/preset/processes" and method == "GET":
            payload = {
                "ok": True,
                "data": {
                    "processes": _process_map(context),
                    "follow": bool(
                        _read_json(context.config_path).get(
                            "preset_follow_foreground", False
                        )
                    ),
                },
            }
        elif path == "/api/preset/processes" and method == "POST":
            payload = {
                "ok": True,
                "data": _set_process_map(context, _read_body(request)),
            }
        elif path == "/api/preset/follow" and method == "POST":
            payload = {
                "ok": True,
                "data": _set_follow_foreground(context, _read_body(request)),
            }
        elif path == "/api/preset/follow-current" and method == "POST":
            payload = {
                "ok": True,
                "data": _add_foreground_process(context, _read_body(request)),
            }
        elif path == "/api/preset/create" and method == "POST":
            body = _read_body(request)
            payload = {"ok": True, "data": _create_preset(context, str(body.get("name") or ""))}
        elif path == "/api/preset/rename" and method == "POST":
            body = _read_body(request)
            payload = {"ok": True, "data": _rename_preset(context, str(body.get("preset") or ""), str(body.get("name") or ""))}
        elif path == "/api/preset/clear-keys" and method == "POST":
            body = _read_body(request)
            payload = {
                "ok": True,
                "data": _clear_preset_keys(context, str(body.get("preset") or "")),
            }
        elif path == "/api/preset/save-defaults" and method == "POST":
            payload = {"ok": True, "data": _save_presets_as_the_defaults(context)}
        elif path == "/api/preset/delete-all" and method == "POST":
            payload = {"ok": True, "data": _delete_all_presets(context)}
        elif path == "/api/preset/restore-defaults" and method == "POST":
            payload = {"ok": True, "data": _restore_default_presets(context)}
        elif path == "/api/preset/delete" and method == "POST":
            body = _read_body(request)
            payload = {"ok": True, "data": _delete_preset(context, str(body.get("preset") or ""))}
        elif path == "/api/presets" and method == "GET":
            keys = _read_json(context.keys_path)
            payload = {
                "ok": True,
                "data": {
                    "presets": _preset_list(context),
                    "active": _read_json(context.config_path).get("active_preset"),
                    "custom": _custom_preset_payload(keys),
                    "names": _preset_names(keys),
                },
            }
        elif path == "/api/autostart" and method == "GET":
            payload = {"ok": True, "data": build_state(context)["autostart"]}
        elif path == "/api/autostart" and method == "POST":
            payload = {"ok": True, "data": _set_autostart(context, _read_body(request))}
        elif path == "/api/config" and method == "POST":
            payload = {"ok": True, "data": _save_config(context, _read_body(request))}
        elif path == "/api/bindings" and method == "POST":
            payload = {"ok": True, "data": _save_bindings(context, _read_body(request))}
        elif path == "/api/action/test" and method == "POST":
            payload = {"ok": True, "data": _test_action(context, _read_body(request))}
        elif path == "/api/app/pick-folder" and method == "POST":
            if context.pick_folder is None:
                raise ApiError(
                    503,
                    "フォルダの選択は利用できません",
                    key="api.error.noFolderPicker",
                )
            payload = {"ok": True, "data": {"path": context.pick_folder()}}
        elif path == "/api/app/pick" and method == "POST":
            if context.pick_file is None:
                raise ApiError(
            503,
            "ファイル選択は利用できません",
            key="api.error.noFilePicker",
        )
            chosen = context.pick_file()
            payload = {"ok": True, "data": {"path": chosen or ""}}
        elif path == "/api/bridge/restart" and method == "POST":
            if context.restart_bridge is None:
                raise ApiError(
            503,
            "ブリッジの再起動は利用できません",
            key="api.error.noBridgeRestart",
        )
            try:
                pid = context.restart_bridge()
            except Exception as exc:  # noqa: BLE001 - reported to the client
                raise ApiError(
            500,
            f"再起動に失敗しました: {exc}",
            key="api.error.restartFailed",
            params={"error": exc},
        ) from None
            payload = {"ok": True, "data": {"pid": pid}}
        elif path == "/api/system/reset" and method == "POST":
            if context.reset_system is None:
                raise ApiError(
            503,
            "システム完全リセットは利用できません",
            key="api.error.notAvailable",
        )
            try:
                result = context.reset_system()
            except Exception as exc:  # noqa: BLE001 - reported to the client
                raise ApiError(
            500,
            f"システム完全リセットに失敗しました: {exc}",
            key="api.error.restartFailed",
            params={"error": exc},
        ) from None
            payload = {"ok": True, "data": result}
        elif path.startswith("/api/"):
            raise ApiError(
            404,
            "未知の API です",
            key="api.error.unknownApi",
        )
        else:
            raise ApiError(
            404,
            "未知のパスです",
            key="api.error.unknownPath",
        )
    except ApiError as exc:
        return exc.status, json.dumps(
            {
                "ok": False,
                "error": exc.message,
                "error_key": exc.key,
                "params": {key: str(value) for key, value in exc.params.items()},
            },
            ensure_ascii=False,
        ).encode("utf-8")
    except Exception as exc:  # noqa: BLE001 - the server never dies
        _log_traceback()
        return 500, json.dumps(
            {"ok": False, "error": f"{type(exc).__name__}: {exc}"},
            ensure_ascii=False,
        ).encode("utf-8")

    return 200, json.dumps(payload, ensure_ascii=False).encode("utf-8")
