"""Run MyVibeRemote with the React window (POC_027A).

The tray stays on pystray, the bridge and the voice path stay in Python and
the window is the React front end served by the local API.  The web view
owns the main thread, the tray runs beside it.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import socket
import sys
import tempfile
import threading
import time
import webview

from standalone.foreground import detect_foreground, profile_for_process
from standalone import capture_overlay
from standalone import glass_bridge
from standalone.mivibe_doctor import render_report, run_doctor_checks
from standalone.web_api import ApiContext, EventHub
from standalone.web_server import UiServer, find_free_port

from bridges.xiaomi.xiaomi_config import APPDATA, CONFIG_PATH, KEYS_CONFIG_PATH, load_config
from bridges.xiaomi.action_runner import run_action
from bridges.xiaomi.xiaomi_config import (
    PRESET_NAMES,
    apply_preset_configuration,
    preset_process_map,
    cycle_preset_configuration,
    load_config,
    available_preset_order,
    load_keys_config,
    migrate_config,
    migrate_keys_config,
    save_config,
    save_keys_config,
)

LOG_DIR = APPDATA / "logs"
# The tests call the same functions the program calls, so they write the
# same log lines.  So while the tests run, the log goes to a temporary
# folder and not to the one of the person who uses the program.  Otherwise
# the log is filled with the words of the tests, and a real problem
# cannot be told from a made up one.
if "unittest" in sys.modules or "pytest" in sys.modules:
    LOG_DIR = Path(tempfile.gettempdir()) / "mivibe-test-logs"
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
CONTROL_PORT = int(os.environ.get("REMOTE_BRIDGE_XIAOMI_CONTROL_PORT", "31690"))
APP_VERSION = "0.7.42"


def _log(message: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    path = LOG_DIR / "host.log"
    # プログラムは数秒ごとに1行書くので、ログはそのままでは際限なく
    # 大きくなる。だから新しい部分を残して小さくする。
    from standalone.log_rotation import trim_the_log

    trim_the_log(path)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")


class Workers:
    """Start and supervise the audio router and the ATVV bridge."""

    def __init__(self) -> None:
        self.audio = None
        self.bridge = None
        self._lock = threading.RLock()

    @staticmethod
    def _spawn(role: str, arguments: list[str], log_path: Path):
        from runtime_launcher import role_command

        LOG_DIR.mkdir(parents=True, exist_ok=True)
        # ワーカーの出力は際限なく増えるので、古い部分を落としておく。
        from standalone.log_rotation import trim_the_log

        trim_the_log(log_path)
        stream = log_path.open("a", encoding="utf-8")
        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        environment["PYTHONIOENCODING"] = "utf-8"
        return __import__("subprocess").Popen(
            role_command(role, arguments, unbuffered=True),
            cwd=str(Path(sys.executable).resolve().parent),
            stdout=stream,
            stderr=__import__("subprocess").STDOUT,
            env=environment,
            creationflags=0x08000000 if os.name == "nt" else 0,
        )

    @staticmethod
    def _stop(process) -> None:
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=3.0)
        except Exception:
            process.kill()

    def _keep_the_logs_small(self) -> None:
        """Keep the logs of the workers small.

        The workers write a line every few seconds, so the files would
        grow for ever without this.
        """

        from standalone.log_rotation import trim_the_log

        while True:
            time.sleep(60.0)
            for name in ("audio.log", "bridge.log"):
                try:
                    trim_the_log(LOG_DIR / name)
                except Exception:  # noqa: BLE001 - the log is a bonus
                    pass

    def start(self) -> None:
        with self._lock:
            self.stop()
            self.audio = self._spawn(
                "audio", ["--parent-pid", str(os.getpid())], LOG_DIR / "audio.log"
            )
            self.bridge = self._spawn(
                "xiaomi-worker",
                ["--config", str(CONFIG_PATH), "--parent-pid", str(os.getpid())],
                LOG_DIR / "bridge.log",
            )
            _log(f"workers started audio={self.audio.pid} bridge={self.bridge.pid}")
        thread = threading.Thread(
            target=self._keep_the_logs_small,
            name="mivibe-log-trim",
            daemon=True,
        )
        thread.start()

    def stop(self) -> None:
        with self._lock:
            self._stop(self.bridge)
            self._stop(self.audio)
            self.bridge = None
            self.audio = None

    def restart_bridge(self) -> int:
        with self._lock:
            self._stop(self.bridge)
            self.bridge = self._spawn(
                "xiaomi-worker",
                ["--config", str(CONFIG_PATH), "--parent-pid", str(os.getpid())],
                LOG_DIR / "bridge.log",
            )
            pid = int(self.bridge.pid)
            time.sleep(0.15)
            _log(f"bridge restarted pid={pid}")
            return pid

    def restart_all(self) -> dict[str, int]:
        """Restart both audio router and remote bridge cleanly."""
        with self._lock:
            self._stop(self.bridge)
            self._stop(self.audio)
            self.audio = self._spawn(
                "audio", ["--parent-pid", str(os.getpid())], LOG_DIR / "audio.log"
            )
            self.bridge = self._spawn(
                "xiaomi-worker",
                ["--config", str(CONFIG_PATH), "--parent-pid", str(os.getpid())],
                LOG_DIR / "bridge.log",
            )
            audio_pid = int(self.audio.pid)
            bridge_pid = int(self.bridge.pid)
            time.sleep(0.2)
            _log(f"workers restarted audio={audio_pid} bridge={bridge_pid}")
            return {"audio_pid": audio_pid, "bridge_pid": bridge_pid}

    def status(self) -> dict:
        with self._lock:
            return {
                "bridge_alive": self.bridge is not None and self.bridge.poll() is None,
                "audio_alive": self.audio is not None and self.audio.poll() is None,
                "bridge_code": self.bridge.poll() if self.bridge else None,
                "audio_code": self.audio.poll() if self.audio else None,
            }



class ControlPortInUse(RuntimeError):
    """Another copy of the application already owns the control port."""


class ControlListener:
    """Listen for the notices the bridge sends to the window.

    ``KEY:<name>:<usage>`` arrives while a button is pressed and feeds the
    key monitor.  ``SHOW:preset`` opens the profile picker.
    """

    def __init__(self, app: "WebApp") -> None:
        self.app = app
        self.socket: socket.socket | None = None
        self.thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.keys: list[dict] = []
        # The battery of the remote, in percent.
        self.battery: int | None = None

    def start(self) -> None:
        """Claim the control port.

        The port is the single instance gate, so it is taken before the
        workers start.  A second copy stops here instead of leaving
        orphaned workers behind.
        """

        listener = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            listener.bind(("127.0.0.1", CONTROL_PORT))
        except OSError as exc:
            listener.close()
            raise ControlPortInUse(
                f"the control port {CONTROL_PORT} is already in use"
            ) from exc
        listener.settimeout(0.5)
        self.socket = listener
        self.thread = threading.Thread(
            target=self._serve, name="mivibe-control", daemon=True
        )
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()
        if self.socket is not None:
            try:
                self.socket.close()
            except OSError:
                pass

    def _serve(self) -> None:
        while not self.stop_event.is_set():
            if self.socket is None:
                return
            try:
                payload, _peer = self.socket.recvfrom(1024)
            except socket.timeout:
                continue
            except OSError:
                break
            message = payload.decode("utf-8", errors="replace").strip()
            try:
                self._handle(message)
            except Exception as exc:  # noqa: BLE001 - one bad notice is no reason to stop
                _log(f"control notice failed: {type(exc).__name__}: {exc}")

    def _handle(self, message: str) -> None:
        if message.startswith("KEY:"):
            parts = message.split(":")
            name = parts[1] if len(parts) > 1 else ""
            usage = parts[2] if len(parts) > 2 else ""
            event_time = time.strftime("%H:%M:%S")
            self.keys.insert(
                0,
                {
                    "name": name,
                    "usage": usage,
                    "at": event_time,
                },
            )
            del self.keys[20:]
            self.app.events.publish(
                {"type": "key", "name": name, "usage": usage, "at": event_time}
            )
        elif message == "SHOW:preset":
            applied = self.app.apply_switch_target()
            _log(f"switch key applied the profile {applied}")
        elif message.startswith("BATT:"):
            # The battery of the remote, in percent.
            parts = message.split(":")
            try:
                self.battery = int(parts[1])
            except (IndexError, ValueError):
                return
            self.app.events.publish(
                {"type": "battery", "battery": self.battery}
            )
            self.app._refresh_tray_title()
        elif message == "QUIT":
            # Another copy of the application was started, so this one
            # ends and the new one takes its place.
            _log("another copy was started, so this one ends")
            self.app.shutdown()

    def recent(self, count: int = 20) -> list[dict]:
        return self.keys[:count]


class ForegroundWatcher:
    """Follow the application in front with the profile that belongs to it.

    The window asks the user for the profile of an application once.  After
    that the switch happens on its own, whenever another application comes
    to the front.
    """

    def __init__(self, app: "WebApp", interval: float = 2.0) -> None:
        self.app = app
        self.interval = max(0.5, float(interval))
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self.last_process = ""

    def start(self) -> None:
        if self.thread is not None:
            return
        self.thread = threading.Thread(
            target=self._run, name="mivibe-foreground", daemon=True
        )
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()

    def _run(self) -> None:
        while not self.stop_event.is_set():
            try:
                self.check()
            except Exception as exc:  # noqa: BLE001 - the watcher never breaks
                _log(f"foreground watcher failed {type(exc).__name__}: {exc}")
            self.stop_event.wait(self.interval)

    def check(self) -> str:
        """Switch the profile when the application in front has one.

        Only a **change** of the application in front switches the
        profile.  Otherwise the profile the user chose would be taken
        away again and again.
        """

        config = load_config(CONFIG_PATH)
        if not bool(config.get("preset_follow_foreground", False)):
            return ""
        app = detect_foreground()
        if app is None or not app.process:
            return ""
        if app.process == self.last_process:
            # The application in front did not change, so the profile the
            # user chose is kept.
            return ""
        self.last_process = app.process
        profile = profile_for_process(app.process, preset_process_map(config))
        if not profile:
            return ""
        active = str(config.get("active_preset") or "")
        if profile == active:
            return ""
        applied = self.app.apply_profile(profile)
        _log(f"foreground {app.process} activated the profile {applied}")
        return applied


class BatteryWatcher:
    """Ask the glasses now and then, so the window can show their state.

    The glasses are asked over Bluetooth, which takes a moment, so it
    happens in a thread of its own.  The answer says the battery, the
    Bluetooth and the network of the glasses.

    The interval is in minutes, so the glasses are left alone long
    enough to sleep.  The user can ask for a new answer with a click.
    """

    def __init__(self, app: "WebApp", interval: float = 60.0) -> None:
        self.app = app
        self.interval = max(5.0, float(interval))
        self.stop_event = threading.Event()
        self.thread: threading.Thread | None = None
        self._startup_fast_tries = 0

    def start(self) -> None:
        if self.thread is not None:
            return
        self.thread = threading.Thread(
            target=self._run, name="mivibe-battery", daemon=True
        )
        self.thread.start()

    def stop(self) -> None:
        self.stop_event.set()

    def _run(self) -> None:
        while not self.stop_event.is_set():
            check_fn = getattr(self.app, "_glasses_startup_ble_check_enabled", None)
            if callable(check_fn) and not check_fn():
                self.stop_event.wait(min(15.0, self.interval))
                continue
            try:
                self.refresh()
            except Exception as exc:  # noqa: BLE001 - the battery is a bonus
                _log(f"the battery of the glasses failed {type(exc).__name__}: {exc}")
            # When the bridge is still starting (error) or PC Bluetooth already
            # lists the glasses before BLE answers, poll quickly for the first
            # ~12 seconds so the header updates fast, then back off to avoid
            # spamming BLE/HTTP when the glasses are asleep or disconnected.
            wifi = self.app.glasses_wifi if isinstance(self.app.glasses_wifi, dict) else {}
            wait_sec = self.interval
            if self.app.glasses_bluetooth:
                self._startup_fast_tries = 0
                # Keep battery, BLE, and Wi-Fi fresh in real time while connected.
                wait_sec = min(15.0, self.interval)
            elif wifi.get("pc_bluetooth_present") or wifi.get("error"):
                if self._startup_fast_tries < 6:
                    self._startup_fast_tries += 1
                    wait_sec = min(2.0, self.interval)
                elif wifi.get("pc_bluetooth_present"):
                    wait_sec = min(15.0, self.interval)
            self.stop_event.wait(wait_sec)

    def refresh(self, force: bool = False) -> dict:
        """Ask the glasses for their state and keep the answer.

        The glasses are asked over Bluetooth for the battery, and over
        the network for the Wi-Fi.  A forced refresh asks them even when
        the answer is fresh, so the user can ask for a new one.
        """

        from standalone import glass_bridge

        # The glasses are asked once: the network answer comes with the
        # contact, and the battery is in the memory of the bridge.
        # 普段の更新は「見ている」と橋に伝える。伝えないと橋は
        # スリープ時間（30 分）待つので、上部の表示が長く
        # 「未接続」のままになる。
        wifi = glass_bridge.wifi_state(force=force, watch=not force)
        answer = glass_bridge.battery(fresh=False, watch=not force)
        bridge_down = (
            isinstance(answer, dict)
            and answer.get("battery") is None
            and not answer.get("bluetooth")
            and "ブリッジ" in str(answer.get("error") or "")
        )
        if not bridge_down or force:
            self.app.glasses_wifi = wifi if isinstance(wifi, dict) else {}
            level = answer.get("battery")
            self.app.glasses_battery = int(level) if isinstance(level, int) else None
            charging = answer.get("charging")
            self.app.glasses_charging = charging if isinstance(charging, bool) else None
            # 電池と接続は別物。電池が読めなくても、グラスはそこにいる。
            self.app.glasses_bluetooth = bool(answer.get("bluetooth")) or bool(
                self.app.glasses_wifi.get("bluetooth_connected")
            )
        wifi_connected = bool(self.app.glasses_wifi.get("connected"))
        self.app._refresh_tray_title()
        # Push immediately over SSE so the header strip updates right away
        # instead of waiting for the next 5-second UI poll.
        try:
            self.app.events.publish(
                {
                    "type": "glasses",
                    "battery": self.app.glasses_battery,
                    "charging": self.app.glasses_charging,
                    "bluetooth": self.app.glasses_bluetooth,
                    "wifi_connected": wifi_connected,
                }
            )
        except Exception:  # noqa: BLE001 - event push is best-effort
            pass
        return {
            "battery": self.app.glasses_battery,
            "charging": self.app.glasses_charging,
            "bluetooth": self.app.glasses_bluetooth,
            "wifi": self.app.glasses_wifi,
        }


class LiveStatusWatcher:
    """Broadcast Gemini Live status deltas over SSE so UI tabs share one check."""

    def __init__(self, app: "WebApp", interval: float = 2.0) -> None:
        self.app = app
        self.interval = max(1.0, float(interval))
        self.stop_event = threading.Event()
        self._last_sig: tuple = ()
        self._offline_streak = 0

    def start(self) -> None:
        threading.Thread(
            target=self._run,
            name="mivibe-live-watch",
            daemon=True,
        ).start()

    def _run(self) -> None:
        from standalone import glass_bridge

        while not self.stop_event.is_set():
            with self.app.events.lock:
                has_subs = bool(self.app.events.subscribers)
            if has_subs:
                try:
                    st = glass_bridge.live_status()
                    if isinstance(st, dict) and st.get("status") == "offline":
                        self._offline_streak += 1
                        if self._offline_streak < 2 and self._last_sig:
                            self.stop_event.wait(self.interval)
                            continue
                    else:
                        self._offline_streak = 0
                    err = st.get("last_error") if isinstance(st, dict) else None
                    err_sig = (err.get("code"), err.get("message"), err.get("at")) if isinstance(err, dict) else None
                    tool = st.get("active_tool") if isinstance(st, dict) else None
                    tool_sig = (
                        (tool.get("name"), tool.get("status"), tool.get("query"), tool.get("at"))
                        if isinstance(tool, dict)
                        else None
                    )
                    sig = (
                        bool(st.get("ws_running")),
                        str(st.get("status") or ""),
                        bool(st.get("wakeup_enabled")),
                        bool(st.get("remote_voice_active")),
                        tool_sig,
                        err_sig,
                    )
                    if sig != self._last_sig:
                        self._last_sig = sig
                        self.app.events.publish({"type": "live", "live": st})
                except Exception:  # noqa: BLE001
                    pass
            self.stop_event.wait(self.interval)


class WebApp:
    """The tray application with the React window."""

    def __init__(self) -> None:
        self.workers = Workers()
        self.window = None
        self.picker = None
        self.server: UiServer | None = None
        self.control = ControlListener(self)
        self.events = EventHub()
        self.foreground = ForegroundWatcher(self)
        self.tray_icon = None
        # The battery of the glasses, in percent.
        self.glasses_battery: int | None = None
        # Whether the glasses are currently charging (E09 GET_BATTERY payload[2]).
        self.glasses_charging: bool | None = None
        # Whether the glasses answer over Bluetooth.  It is None when
        # they have not been asked yet.
        self.glasses_bluetooth: bool | None = None
        # The network of the glasses, as the screen shows it.
        self.glasses_wifi: dict = {}
        self.battery = BatteryWatcher(self, self._glasses_refresh_seconds())
        self.live_watch = LiveStatusWatcher(self, interval=2.0)
        # The countdown of the capture of the screen.  The layer of the
        # HTTP makes an overlay through this seam, so it does not have
        # to import the module of the windows itself.
        self.capture_overlay = capture_overlay.show_overlay
        # The context of the API, which is made once, so the report of
        # the checks is kept.
        self._api_context: ApiContext | None = None

    # -- api -----------------------------------------------------------
    def _apply_preset(self, preset: str) -> str:
        """Switch the active profile and store the bindings of the new one."""

        config = load_config(CONFIG_PATH)
        keys = load_keys_config(KEYS_CONFIG_PATH)
        applied = apply_preset_configuration(config, keys, preset)
        save_config(config, CONFIG_PATH)
        save_keys_config(keys, KEYS_CONFIG_PATH)
        _log(f"preset activated {applied}")
        self._refresh_tray_title()
        return applied

    def apply_profile(self, preset: str) -> str:
        """Switch the profile and tell the window about it."""

        applied = self._apply_preset(preset)
        self.events.publish({"type": "switched", "preset": applied})
        return applied

    def _run_power_action(self) -> str:
        """Start the application the new profile maps to the power key."""

        keys = load_keys_config(KEYS_CONFIG_PATH)
        actions = (keys.get("button_bindings") or {}).get("power") or []
        if not actions:
            return "power mapping is empty"
        summary = run_action(actions)
        _log(f"power action after the switch: {summary}")
        return summary

    def _cycle_preset(self) -> str:
        """Move to the next profile and store the bindings of the current one."""

        config = load_config(CONFIG_PATH)
        keys = load_keys_config(KEYS_CONFIG_PATH)
        applied = cycle_preset_configuration(config, keys)
        save_config(config, CONFIG_PATH)
        save_keys_config(keys, KEYS_CONFIG_PATH)
        _log(f"preset cycled to {applied}")
        return applied

    def _battery(self) -> dict:
        """The battery of the remote and of the glasses, in percent."""

        return {
            "remote": self.control.battery,
            "glasses": self.glasses_battery,
        }

    def _glasses_startup_ble_check_enabled(self) -> bool:
        """Whether automatic startup/background BLE polling is enabled."""
        try:
            config = load_config(CONFIG_PATH)
            return config.get("glasses_startup_ble_check", True) is not False
        except Exception:  # noqa: BLE001 - default safely to True
            return True

    def _glasses_refresh_seconds(self) -> float:
        """How often the state of the glasses is asked, in seconds.

        The setting is in minutes, so the glasses are left alone long
        enough to sleep.
        """

        try:
            config = load_config(CONFIG_PATH)
        except Exception:  # noqa: BLE001 - the setting is a help
            return 60.0
        try:
            minutes = float(config.get("glasses_refresh_minutes", 1) or 1)
        except (TypeError, ValueError):
            minutes = 1.0
        return max(1.0, minutes) * 60.0

    def _glasses_wifi(self) -> dict:
        """The network of the glasses, as the screen shows it."""

        return self.glasses_wifi

    def refresh_glasses(self) -> dict:
        """Ask the glasses for a fresh answer, and give it back."""

        return self.battery.refresh(force=True)

    def _glasses_bluetooth(self) -> bool | None:
        """Whether the glasses answer over Bluetooth."""

        return self.glasses_bluetooth

    def _glasses_charging(self) -> bool | None:
        """Whether the glasses are currently charging."""

        return self.glasses_charging

    def _system_reset(self) -> dict:
        """Fully reset runtime state and restart workers while preserving user settings."""
        from standalone import glass_bridge

        glasses_result = glass_bridge.system_reset()
        pids = self.workers.restart_all()
        self.glasses_battery = None
        self.glasses_charging = None
        self.glasses_bluetooth = None
        self.glasses_wifi = {}
        self.live_watch._last_sig = ()
        try:
            self.events.publish({"type": "state"})
            if isinstance(glasses_result, dict) and isinstance(glasses_result.get("live"), dict):
                self.events.publish({"type": "live", "live": glasses_result["live"]})
        except Exception:  # noqa: BLE001
            pass

        def _refresh_after_reset() -> None:
            try:
                self.battery.refresh(force=True)
            except Exception as exc:  # noqa: BLE001
                _log(f"refresh after system reset failed: {exc}")

        threading.Thread(
            target=_refresh_after_reset, name="mivibe-reset-refresh", daemon=True
        ).start()
        _log(
            f"system full reset completed audio={pids['audio_pid']} "
            f"bridge={pids['bridge_pid']} glasses_ok={bool(glasses_result.get('ok'))}"
        )
        return {
            "ok": True,
            "audio_pid": pids["audio_pid"],
            "bridge_pid": pids["bridge_pid"],
            "glasses_ok": bool(glasses_result.get("ok")),
            "glasses_reset": glasses_result,
            "settings_preserved": True,
        }

    def _context(self) -> ApiContext:
        # The context is made once, so the report of the checks is kept
        # and the screen of the checks opens at once.
        if self._api_context is not None:
            return self._api_context
        self._api_context = ApiContext(
            config_path=CONFIG_PATH,
            keys_path=KEYS_CONFIG_PATH,
            log_dir=LOG_DIR,
            worker_status=self.workers.status,
            restart_bridge=self.workers.restart_bridge,
            reset_system=self._system_reset,
            pick_file=self.pick_file,
            pick_folder=self.pick_folder,
            save_picture=self.save_picture,
            run_action=self._run_action,
            apply_preset=self._apply_preset,
            cycle_preset=self._cycle_preset,
            run_power_action=self._run_power_action,
            recent_keys=self.control.recent,
            battery=self._battery,
            glasses_bluetooth=self._glasses_bluetooth,
            glasses_charging=self._glasses_charging,
            glasses_wifi=self._glasses_wifi,
            refresh_glasses=self.refresh_glasses,
            events=self.events,
            set_window_visible=self.set_window_visible,
            capture_overlay=self.capture_overlay,
            refresh_icon=self._refresh_the_icon,
            available_presets=lambda: list(
                available_preset_order(load_keys_config(KEYS_CONFIG_PATH))
            ),
        )
        return self._api_context

    @staticmethod
    def _run_action(actions) -> str:
        return run_action(actions)

    def _ask_for_a_place(
        self, dialog: int, label: str, **options
    ) -> str:
        """Ask the user for a place on the disk.

        The path is returned.  It is empty when the window is not there,
        when the place was not chosen, or when the dialog failed.
        """

        if self.window is None:
            return ""
        try:
            chosen = self.window.create_file_dialog(dialog, **options)
        except Exception as exc:  # noqa: BLE001 - the dialog may fail
            _log(f"the {label} dialog failed: {type(exc).__name__}: {exc}")
            return ""
        if not chosen:
            return ""
        return str(chosen[0])

    def pick_file(self) -> str:
        """Ask the user for a program.  The path is empty when there is none."""

        return self._ask_for_a_place(
            webview.OPEN_DIALOG,
            "file",
            allow_multiple=False,
            file_types=("Executable (*.exe)", "All files (*.*)"),
        )

    def pick_folder(self) -> str:
        """Ask the user for a folder.  The path is empty when there is none."""

        # フォルダの窓は FOLDER_DIALOG。OPEN_DIALOG の directory は
        # 「最初の場所」という**文字列**で、True を渡すと pythonnet が
        # TypeError になる（フォルダ選択はいつも失敗していた）。
        return self._ask_for_a_place(
            webview.FOLDER_DIALOG,
            "folder",
        )

    def save_picture(self, name: str) -> str:
        """Write one picture of the glasses where the user wants it.

        The path of the picture is returned.  It is empty when the place
        was not chosen or when the picture could not be written.
        """

        source = glass_bridge.capture_path(name)
        if source is None:
            _log(f"the picture {name} is not there")
            return ""
        target = self._ask_for_a_place(
            webview.SAVE_DIALOG,
            "save",
            save_filename=source.name,
            file_types=("JPEG (*.jpg)", "All files (*.*)"),
        )
        if not target:
            return ""
        target = Path(target)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
        except OSError as exc:
            _log(f"the picture could not be written: {exc}")
            return ""
        _log(f"the picture was written to {target}")
        return str(target)

    # -- tray ----------------------------------------------------------
    def _build_tray(self):
        import pystray

        def open_section(section: str):
            self.open(section)

        def restart_bridge(_icon, _item):
            try:
                self.workers.restart_bridge()
            except Exception as exc:  # noqa: BLE001 - the tray never dies
                _log(f"bridge restart failed: {exc}")

        def show_doctor(_icon, _item):
            try:
                lines = render_report(run_doctor_checks())
            except Exception:  # noqa: BLE001 - the tray never dies
                lines = "doctor failed"
            _log("doctor requested\n" + lines)

        def quit_app(_icon, _item):
            self.shutdown()

        # The tray of the system speaks one simple language, so it stays the
        # same in every setup of Windows.
        menu = pystray.Menu(
            pystray.MenuItem(
                "Open", lambda: open_section("buttons"), default=True
            ),
            pystray.MenuItem("Diagnostics", lambda: open_section("doctor")),
            pystray.MenuItem("Status", lambda: open_section("status")),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Restart bridge", restart_bridge),
            pystray.MenuItem("Quit", quit_app),
        )
        icon = pystray.Icon(
            "mivibe",
            icon=self._icon_image(),
            title=self._tray_title(),
            menu=menu,
        )
        self.tray_icon = icon
        return icon

    def _tray_title(self) -> str:
        """The tip of the icon of the tray.

        It shows the profile that is in use, whether the remote and the
        glasses are connected, and how much battery they have left.
        """

        try:
            config = load_config(CONFIG_PATH)
            active = str(config.get("active_preset") or "")
        except Exception:  # noqa: BLE001 - the tip is a bonus
            active = ""
        name = ""
        if active:
            name = PRESET_NAMES.get(active, "")
            if not name:
                try:
                    from bridges.xiaomi.xiaomi_config import custom_preset_definitions

                    details = custom_preset_definitions(
                        load_keys_config(KEYS_CONFIG_PATH)
                    ).get(active)
                    if isinstance(details, dict):
                        name = str(details.get("name") or "")
                except Exception:  # noqa: BLE001 - the tip is a bonus
                    name = ""
            if not name:
                name = active
        lines = ["MyVibeRemote"]
        if name:
            lines[0] = f"MyVibeRemote - {name}"
        lines.extend(self._tray_devices())
        # The tip of the icon is shown in several lines, so the devices
        # have a line of their own.
        return "\n".join(lines)

    def _tray_devices(self) -> list[str]:
        """The devices, with the state and the battery they have left."""

        lines: list[str] = []
        remote = self.control.battery
        if remote is not None:
            lines.append(f"RC: connected, {remote}%")
        else:
            lines.append("RC: not connected")
        glasses = self.glasses_battery
        bluetooth = self.glasses_bluetooth
        if bluetooth is None:
            # まだ聞いていない。電池で分かる範囲で言う。
            if glasses is not None:
                lines.append(f"GL: connected, {glasses}%")
            else:
                lines.append("GL: not connected")
        elif bluetooth:
            # グラスはいる。電池は読めていないだけ。
            if glasses is not None:
                lines.append(f"GL: connected, {glasses}%")
            else:
                lines.append("GL: connected")
        elif glasses is not None:
            lines.append(f"GL: not connected, {glasses}%")
        else:
            lines.append("GL: not connected")
        return lines

    def _refresh_tray_title(self) -> None:
        """Show the profile that is in use in the tip of the icon."""

        icon = getattr(self, "tray_icon", None)
        if icon is None:
            return
        try:
            icon.title = self._tray_title()
        except Exception:  # noqa: BLE001 - the tip is a bonus
            pass

    @staticmethod
    def _icon_image():
        """The picture of the tray, the same as the one of the installer."""

        from standalone.app_icon import draw_icon

        return draw_icon(64)

    def _write_the_icon_of_the_user(self) -> None:
        """Write the picture that the user picked into the icon file.

        The file is written before the tray is made, so the tray and the
        window show the picture that the user chose.  The shortcut of the
        desktop shows the same file.
        """

        from standalone import app_icon
        from standalone import desktop_icon

        try:
            app_icon.write_the_live_icon()
        except Exception as exc:  # noqa: BLE001 - the picture is a bonus
            _log(f"the icon of the user could not be written: {exc}")
        desktop_icon.refresh_the_desktop_icon()

    def _refresh_the_icon(self) -> None:
        """Show the picture that the user picked in the tray and the window.

        The tray shows the picture of the program, so it has to be
        redrawn when the user picks another one.  The window of the
        program shows it in the taskbar as well.
        """

        from standalone.app_icon import set_window_icon

        icon = getattr(self, "tray_icon", None)
        if icon is not None:
            try:
                icon.icon = self._icon_image()
            except Exception as exc:  # noqa: BLE001 - the picture is a bonus
                _log(f"the tray icon could not be changed: {exc}")
        try:
            set_window_icon("MyVibeRemote")
        except Exception as exc:  # noqa: BLE001 - the picture is a bonus
            _log(f"the window icon could not be changed: {exc}")

    def _set_window_icon(self) -> None:
        """Give the window the picture of the tray.

        The taskbar shows the picture of the window, so it has to be set
        there as well.  The window appears a little after the start, so
        the picture is given in a thread of its own.
        """

        from standalone.app_icon import set_window_icon

        def run() -> None:
            for _ in range(60):
                try:
                    if set_window_icon("MyVibeRemote"):
                        return
                except Exception:  # noqa: BLE001 - the picture is a bonus
                    pass
                time.sleep(0.5)

        threading.Thread(target=run, name="mivibe-window-icon", daemon=True).start()

    def _run_tray(self) -> None:
        icon = self._build_tray()
        threading.Thread(target=icon.run, name="mivibe-tray", daemon=True).start()

    # -- window --------------------------------------------------------
    def minimize_to_tray(self) -> None:
        """Put the window away and leave the tray icon."""

        if self.window is None:
            return
        try:
            self.window.hide()
        except Exception as exc:  # noqa: BLE001 - the tray keeps the app alive
            _log(f"window hide failed: {type(exc).__name__}: {exc}")

    def set_window_visible(self, visible: bool) -> bool:
        """Show the window again, or put it away for a moment.

        The capture of the screen puts the window away while the user
        points at the place, and shows it again when the point is taken.
        Unlike the tray, this hide is a short visit, so it can be undone
        and a window that was minimized is brought back first.  The
        answer is False when there is no window or the window does not
        want to, and it never raises.
        """

        window = self.window
        if window is None:
            return False
        try:
            if visible:
                restore = getattr(window, "restore", None)
                if callable(restore):
                    restore()
                window.show()
            else:
                window.hide()
            return True
        except Exception as exc:  # noqa: BLE001 - the capture goes on without the window
            _log(f"window visible failed: {type(exc).__name__}: {exc}")
            return False

    def on_closing(self) -> bool:
        """What the X button of the window means.

        The window goes to the tray and the app keeps running, so the
        remote keeps working in the background.  The app ends from the
        tray, where the end is written.
        """

        self.minimize_to_tray()
        return False

    def _watch_the_closing(self) -> None:
        """Ask what the X button means, before the window goes away.

        The event of the window can stop the closing, so the window can
        go to the tray instead.
        """

        if self.window is None:
            return
        try:
            self.window.events.closing += self._on_closing
        except Exception as exc:  # noqa: BLE001 - the X button must not fail
            _log(f"the closing event could not be watched: {exc}")

    def _on_closing(self) -> bool:
        # True lets the window close.
        return self.on_closing()

    def apply_switch_target(self) -> str:
        """Activate the profile that the screen selected for the switch key.

        Every profile has its own switch setting, so the profile in use
        decides which profile the switch key activates and whether the
        application is started after it.
        """

        from bridges.xiaomi.xiaomi_config import preset_switch_setting

        config = load_config(CONFIG_PATH)
        active = str(config.get("active_preset") or "")
        setting = preset_switch_setting(config, active)
        target = str(setting.get("target") or active)
        if not target:
            return ""
        applied = self._apply_preset(target)
        if bool(setting.get("launch", False)):
            try:
                self._run_power_action()
            except Exception as exc:  # noqa: BLE001 - the launch is optional
                _log(f"power action after the switch failed: {exc}")
        self.events.publish({"type": "switched", "preset": applied})
        return applied

    def open(self, section: str) -> None:
        if self.window is None:
            return
        try:
            self.window.load_url(f"{self.server.url}#{section}")
            self.window.show()
        except Exception as exc:  # noqa: BLE001 - never break the tray
            _log(f"window open failed: {type(exc).__name__}: {exc}")

    def shutdown(self) -> None:
        """End the application.

        The window is **not** closed here.  When the user says "end" in
        the question of the X button, this runs on the thread of the
        window, and a window that waits for itself to close waits for
        ever.  The process ends instead, and the window goes with it.
        """

        for name, step in (
            ("the workers", self.workers.stop),
            ("the control", self.control.stop),
            ("the server", self.server.stop if self.server else None),
        ):
            if step is None:
                continue
            try:
                step()
            except Exception as exc:  # noqa: BLE001 - the app ends anyway
                _log(f"shutdown: {name} could not be stopped: {exc}")
        _log("shutdown: the app ends")
        os._exit(0)

    def _startup_profile(self) -> str:
        """Return the profile that the application loads at the start.

        The start script may name one, the settings keep one, and the
        profile in use is the last one.
        """

        wanted = str(os.environ.get("MIVIBE_STARTUP_PROFILE", "") or "").strip()
        if wanted:
            return wanted
        try:
            config = load_config(CONFIG_PATH)
        except Exception:  # noqa: BLE001 - the app starts anyway
            config = {}
        stored = str(config.get("startup_profile") or "").strip()
        if stored:
            return stored
        return str(config.get("active_preset") or "").strip()

    def _apply_startup_profile(self) -> str:
        """Activate the profile that was selected at the start."""

        target = self._startup_profile()
        if not target:
            return ""
        try:
            applied = self._apply_preset(target)
        except Exception as exc:  # noqa: BLE001 - the start must go on
            _log(f"startup profile {target} failed: {type(exc).__name__}: {exc}")
            return ""
        _log(f"startup profile applied {applied}")
        return applied

    def run(self) -> None:
        # The bridge sends its notices to this port, so both have to agree.
        os.environ["REMOTE_BRIDGE_XIAOMI_CONTROL_PORT"] = str(CONTROL_PORT)
        # The window owns the migration of the configuration, so the bridge
        # worker only reads the result and the two never write at once.
        self._migrate_configuration()
        # The control port is the single instance gate.  It is claimed
        # before the workers start, so a second copy stops here instead of
        # leaving orphaned workers behind.
        self.control.start()
        self.foreground.start()
        self.battery.start()
        self.live_watch.start()
        try:
            self.workers.start()
            self._apply_startup_profile()
            # The report of the checks is made in the background, so the
            # screen of the checks opens at once.
            self._warm_the_doctor_report()

            port = find_free_port()
            self.server = UiServer(self._context(), port=port).start()
            _log(f"ui server on {self.server.url}")
            self._publish_url(self.server.url)

            self.window = webview.create_window(
                "MyVibeRemote",
                f"{self.server.url}#buttons",
                width=1280,
                height=860,
                min_size=(940, 620),
                background_color="#070910",
            )
            self._watch_the_closing()
            self._write_the_icon_of_the_user()
            self._run_tray()
            self._set_window_icon()
            webview.start(debug=False)
        finally:
            # Closing the window ends the web view, and the workers have to
            # go with it.  A bridge that stays behind keeps the single
            # instance lock and the next start has no working bridge.
            self.foreground.stop()
            self.workers.stop()
            self.control.stop()

    def _warm_the_doctor_report(self) -> None:
        """Make the report of the checks, so the screen opens at once.

        One of the checks waits for the voice server, so the report is
        made in the background while the program starts.
        """

        def run() -> None:
            try:
                self._context().doctor.payload()
            except Exception as exc:  # noqa: BLE001 - the report says it
                _log(f"the report of the checks could not be made: {exc}")

        threading.Thread(target=run, name="mivibe-doctor-warm", daemon=True).start()

    def _migrate_configuration(self) -> None:
        """Store the migrated configuration once, before the workers read it."""

        try:
            migrate_config(CONFIG_PATH)
            migrate_keys_config(KEYS_CONFIG_PATH)
            self._merge_builtin_presets()
        except Exception as exc:  # noqa: BLE001 - the start must go on
            _log(f"configuration migration failed: {type(exc).__name__}: {exc}")

    @staticmethod
    def _merge_builtin_presets() -> None:
        """Let the profiles of the factory take the place of the ones of the user.

        A profile of the user with the name of a profile of the factory
        (Obsidian) becomes that profile, so the window shows one and not
        two.
        """

        from bridges.xiaomi.xiaomi_config import merge_builtin_presets

        config = load_config(CONFIG_PATH)
        keys = load_keys_config(KEYS_CONFIG_PATH)
        if not merge_builtin_presets(config, keys):
            return
        save_config(config, CONFIG_PATH)
        save_keys_config(keys, KEYS_CONFIG_PATH)
        _log("the profiles of the factory took the place of the ones of the user")

    @staticmethod
    def _publish_url(url: str) -> None:
        """Write the address of the window to a file.

        The port changes when the preferred one is taken, so the start
        script reads the real address from here.
        """

        try:
            APPDATA.mkdir(parents=True, exist_ok=True)
            (APPDATA / "ui_url.txt").write_text(url, encoding="utf-8")
        except OSError as exc:
            _log(f"the window address could not be written: {exc}")


def _control_port_is_taken() -> bool:
    """Tell whether another copy owns the control port."""

    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.bind(("127.0.0.1", CONTROL_PORT))
    except OSError:
        return True
    finally:
        probe.close()
    return False


def _ask_the_running_one_to_end(timeout: float = 12.0) -> bool:
    """Ask the copy that is already running to end.

    The copy that is running ends, and this one takes its place.  True
    means the port is free again.
    """

    try:
        client = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            client.sendto(b"QUIT", ("127.0.0.1", CONTROL_PORT))
        finally:
            client.close()
    except OSError as exc:
        _log(f"the running copy could not be asked to end: {exc}")
        return False
    deadline = time.monotonic() + max(0.0, float(timeout))
    while time.monotonic() < deadline:
        if not _control_port_is_taken():
            _log("the running copy ended")
            return True
        time.sleep(0.25)
    return False


def _show_message(title: str, body: str) -> None:
    """Show one message box instead of a crash dialog."""

    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, body, title, 0x40)
    except Exception:  # noqa: BLE001 - the log is the fallback
        try:
            print(f"{title}: {body}", flush=True)
        except Exception:
            pass


def _attach_console_log() -> None:
    """Keep the output of a window without a console in a log file.

    The application starts with pythonw, so it has no console window.  A
    handle that is left over from the script that started it would point
    to a console that is gone, so the output always goes to the log file.
    """

    under_pythonw = str(sys.executable).lower().endswith("pythonw.exe")
    if not under_pythonw and sys.stdout is not None and sys.stderr is not None:
        _enable_fault_handler()
        return
    try:
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        stream = (LOG_DIR / "console.log").open("a", encoding="utf-8", buffering=1)
    except OSError:
        return
    sys.stdout = stream
    sys.stderr = stream
    _enable_fault_handler()


def _enable_fault_handler() -> None:
    """Write the Python trace of a crash into the log.

    A crash of a native part leaves nothing behind, so the place of the
    crash is only known when Python writes it down itself.
    """

    try:
        import faulthandler

        if not faulthandler.is_enabled():
            faulthandler.enable(file=sys.stderr, all_threads=True)
    except Exception:  # noqa: BLE001 - the handler is a help, not a must
        pass


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    _attach_console_log()
    if arguments[:1] == ["--role"]:
        # A packaged worker is the same executable with a role.  Without this
        # the worker would start a second copy of the whole application.
        if len(arguments) < 2:
            _log("the internal role is missing")
            return 2
        from remote_bridge_hub import run_internal_role_safely

        return run_internal_role_safely(arguments[1], arguments[2:])

    # The scale of the screen has to be known before any window is made,
    # because the screen click action needs the real position of the
    # pointer and a window that does not know the scale is placed in a
    # scaled up space.  Only the window of the application needs it, so
    # the workers are left alone.
    from standalone.dpi_awareness import set_dpi_awareness

    _log(f"the awareness of the screen: {set_dpi_awareness()}")

    app = WebApp()
    try:
        app.run()
    except ControlPortInUse as exc:
        # Another copy owns the control port.  It is asked to end, and
        # this one takes its place.
        _log(f"another copy is already running: {exc}")
        if not _ask_the_running_one_to_end():
            _show_message(
                "MyVibeRemote",
                "MyVibeRemote は既に起動しています。\n"
                "トレイのアイコンから終了してから、もう一度起動してください。",
            )
            return 0
        app = WebApp()
        try:
            app.run()
        except Exception as exc:  # noqa: BLE001 - report to the log
            _log(f"fatal error: {type(exc).__name__}: {exc}")
            _show_message(
                "MyVibeRemote",
                f"起動に失敗しました。\n{type(exc).__name__}: {exc}\n\n"
                f"詳細: {LOG_DIR / 'host.log'}",
            )
            return 1
        return 0
    except Exception as exc:  # noqa: BLE001 - report to the log
        _log(f"fatal error: {type(exc).__name__}: {exc}")
        _show_message(
            "MyVibeRemote",
            f"起動に失敗しました。\n{type(exc).__name__}: {exc}\n\n"
            f"詳細: {LOG_DIR / 'host.log'}",
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
