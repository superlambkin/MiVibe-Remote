#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One-tray supervisor for the Xiaomi remote bridge."""

from __future__ import annotations

import ctypes
from dataclasses import dataclass
import json
import os
from pathlib import Path
import queue
import socket
import subprocess
import sys
import threading
import time
from urllib.parse import urlparse
import uuid
import webbrowser

from PIL import Image, ImageDraw
import psutil

from runtime_launcher import application_root, role_command
from bridges.audio_client import AudioRouterClient, AudioRouterError


APP_NAME = "遥控器中心"
APP_ID = "RemoteBridgeHub"
APP_VERSION = "0.6.29"
DEFAULT_COMMUNITY_URL = "https://ai.2655ai.com/voice#community"
VB_CABLE_URL = "https://vb-audio.com/Cable/"
SHOW_PORT = 28690
CREATE_NO_WINDOW = 0x08000000

APPDATA = Path(os.environ.get("APPDATA", str(Path.home()))) / APP_ID
LOG_DIR = APPDATA / "logs"
CONFIG_PATH = APPDATA / "config.json"
HUB_LOG = LOG_DIR / "hub.log"
XIAOMI_CONFIG_PATH = APPDATA / "xiaomi.json"

_LOG_LOCK = threading.Lock()
_APP_MUTEX = None
INTERNAL_ROLES = frozenset(
    {
        "audio",
        "xiaomi-worker",
        "xiaomi-hid-injector",
        "xiaomi-settings",
        "aiglasses-bridge",
    }
)


def now_text() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def app_log(message: str) -> None:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    with _LOG_LOCK:
        try:
            if HUB_LOG.exists() and HUB_LOG.stat().st_size > 3_000_000:
                backup = HUB_LOG.with_suffix(".log.1")
                if backup.exists():
                    backup.unlink()
                HUB_LOG.rename(backup)
        except OSError:
            pass
        with HUB_LOG.open("a", encoding="utf-8") as stream:
            stream.write(f"[{now_text()}] {message}\n")


def default_config() -> dict:
    return {
        "version": APP_VERSION,
        "auto_restart": True,
        "start_minimized": True,
        "community_url": DEFAULT_COMMUNITY_URL,
        "enabled": {"xiaomi": True},
    }


def load_config() -> dict:
    APPDATA.mkdir(parents=True, exist_ok=True)
    config = default_config()
    if CONFIG_PATH.exists():
        try:
            loaded = json.loads(CONFIG_PATH.read_text(encoding="utf-8-sig"))
            config.update(loaded)
            config["enabled"] = {
                **default_config()["enabled"],
                **loaded.get("enabled", {}),
            }
        except Exception as exc:
            app_log(f"config load warning: {exc}")
    config["version"] = APP_VERSION
    config["community_url"] = validated_community_url(
        config.get("community_url")
    ) or DEFAULT_COMMUNITY_URL
    config.pop("python", None)
    save_config(config)
    return config


def save_config(config: dict) -> None:
    APPDATA.mkdir(parents=True, exist_ok=True)
    content = json.dumps(config, ensure_ascii=False, indent=2) + "\n"
    temp_path = CONFIG_PATH.with_name(
        f".{CONFIG_PATH.name}.{os.getpid()}.{threading.get_ident()}.tmp"
    )
    try:
        with temp_path.open("w", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp_path, CONFIG_PATH)
    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError:
            pass


def open_folder(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)
    subprocess.Popen(["explorer.exe", str(path)])


def validated_community_url(value: object) -> str:
    candidate = str(value or "").strip()
    try:
        parsed = urlparse(candidate)
    except ValueError:
        return ""
    if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
        return ""
    return candidate


def open_community_page(value: object = DEFAULT_COMMUNITY_URL) -> bool:
    url = validated_community_url(value)
    if not url:
        return False
    try:
        return bool(webbrowser.open(url, new=2))
    except Exception as exc:
        app_log(f"community page open warning: {exc}")
        return False


def acquire_single_instance() -> bool:
    global _APP_MUTEX
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel32.CreateMutexW(None, False, "Local\\RemoteBridgeHub")
    if not handle:
        return True
    if kernel32.GetLastError() == 183:
        kernel32.CloseHandle(handle)
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as client:
                client.sendto(b"SHOW", ("127.0.0.1", SHOW_PORT))
        except OSError:
            pass
        return False
    _APP_MUTEX = handle
    return True


def cleanup_legacy_processes() -> None:
    current_pid = os.getpid()
    matches: list[psutil.Process] = []
    for process in psutil.process_iter(["pid", "name", "cmdline"]):
        try:
            if process.pid == current_pid:
                continue
            name = (process.info.get("name") or "").casefold()
            command = " ".join(process.info.get("cmdline") or []).casefold()
            dispatched_role = "--role" in command and (
                name.startswith("remotebridgehub")
                or "remote_bridge_hub.py" in command
            )
            if (
                name not in {"python.exe", "pythonw.exe"}
                and not dispatched_role
            ):
                continue
            legacy = (
                dispatched_role
                or "atvv_live_bridge.py" in command
                or "vb_cable_sink.py" in command
                or "audio_router.py" in command
            )
            if legacy:
                matches.append(process)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    for process in matches:
        try:
            for child in process.children(recursive=True):
                child.terminate()
            process.terminate()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    if matches:
        psutil.wait_procs(matches, timeout=3.0)
        for process in matches:
            try:
                if process.is_running():
                    process.kill()
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        app_log(f"legacy cleanup count={len(matches)}")


@dataclass(frozen=True)
class BridgeSpec:
    bridge_id: str
    name: str
    role: str
    arguments: tuple[str, ...] = ()
    log_path: Path | None = None


class ManagedBridge:
    def __init__(self, spec: BridgeSpec):
        self.spec = spec
        self.process: subprocess.Popen | None = None
        self.log_stream = None
        self.last_start = 0.0
        self.last_exit_code: int | None = None
        self.restart_after = 0.0

    @property
    def alive(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def start(self) -> None:
        if self.alive:
            return
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        log_path = self.spec.log_path or (LOG_DIR / f"{self.spec.bridge_id}.log")
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_stream = log_path.open("a", encoding="utf-8", buffering=1)
        environment = os.environ.copy()
        environment["PYTHONUTF8"] = "1"
        environment["PYTHONIOENCODING"] = "utf-8"
        arguments = (
            value.replace("{parent_pid}", str(os.getpid()))
            for value in self.spec.arguments
        )
        command = role_command(self.spec.role, arguments, unbuffered=True)
        self.process = subprocess.Popen(
            command,
            cwd=str(application_root()),
            env=environment,
            stdout=self.log_stream,
            stderr=subprocess.STDOUT,
            creationflags=CREATE_NO_WINDOW,
        )
        self.last_start = time.monotonic()
        self.last_exit_code = None
        app_log(
            f"started {self.spec.bridge_id} pid={self.process.pid} "
            f"role={self.spec.role}"
        )

    def stop(self) -> None:
        process = self.process
        self.process = None
        if process is not None and process.poll() is None:

            try:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=4.0)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=2.0)
            except OSError:
                pass
        if process is not None:
            self.last_exit_code = process.poll()
        if self.log_stream is not None:
            try:
                self.log_stream.close()
            except OSError:
                pass
            self.log_stream = None
        app_log(f"stopped {self.spec.bridge_id} code={self.last_exit_code}")

    def restart(self) -> int:
        self.stop()
        time.sleep(0.2)
        self.start()
        if self.process is None or self.process.poll() is not None:
            raise RuntimeError(f"{self.spec.bridge_id} failed to restart")
        return int(self.process.pid)

    def observe_exit(self) -> None:
        if self.process is None or self.process.poll() is None:
            return
        self.last_exit_code = self.process.returncode
        app_log(
            f"exited {self.spec.bridge_id} code={self.last_exit_code} "
            f"uptime={time.monotonic() - self.last_start:.1f}s"
        )
        self.process = None
        if self.log_stream is not None:
            try:
                self.log_stream.close()
            except OSError:
                pass
            self.log_stream = None
        retry_delay = (
            30.0
            if self.spec.bridge_id == "audio" and self.last_exit_code == 20
            else 3.0
        )
        self.restart_after = time.monotonic() + retry_delay


class BridgeManager:
    def __init__(self, config: dict):
        self.config = config
        specs = (
            BridgeSpec(
                "xiaomi",
                "Xiaomi Bluetooth Remote 2 Pro",
                "xiaomi-worker",
                ("--config", str(XIAOMI_CONFIG_PATH)),
            ),
        )
        self.bridges = {
            spec.bridge_id: ManagedBridge(spec) for spec in specs
        }
        self.audio_router = ManagedBridge(
            BridgeSpec(
                "audio",
                "音频路由",
                "audio",
                ("--parent-pid", "{parent_pid}"),
            )
        )
        self.audio_client = AudioRouterClient("hub", timeout=0.25)

    def wait_for_audio_ready(self, timeout: float = 5.0) -> bool:
        deadline = time.monotonic() + timeout
        last_error: Exception | None = None
        while time.monotonic() < deadline:
            if not self.audio_router.alive:
                break
            try:
                self.audio_client.status()
                return True
            except (AudioRouterError, OSError) as exc:
                last_error = exc
                time.sleep(0.05)
        app_log(f"audio ready timeout: {last_error or 'router exited'}")
        return False

    def enabled(self, bridge_id: str) -> bool:
        return bool(self.config.get("enabled", {}).get(bridge_id, True))

    def set_enabled(self, bridge_id: str, enabled: bool) -> None:
        self.config.setdefault("enabled", {})[bridge_id] = bool(enabled)
        save_config(self.config)
        bridge = self.bridges[bridge_id]
        if enabled:
            bridge.start()
        else:
            bridge.stop()

    def start_enabled(self) -> None:
        try:
            self.audio_router.start()
            self.wait_for_audio_ready()
        except Exception as exc:
            app_log(f"start error audio: {exc}")
        for bridge_id, bridge in self.bridges.items():
            if self.enabled(bridge_id):
                try:
                    bridge.start()
                except Exception as exc:
                    app_log(f"start error {bridge_id}: {exc}")

    def ensure_running(self) -> None:
        self.audio_router.observe_exit()
        if (
            not self.audio_router.alive
            and self.config.get("auto_restart", True)
            and time.monotonic() >= self.audio_router.restart_after
        ):
            try:
                self.audio_router.start()
            except Exception as exc:
                self.audio_router.restart_after = time.monotonic() + 5.0
                app_log(f"auto-restart error audio: {exc}")
        for bridge_id, bridge in self.bridges.items():
            bridge.observe_exit()
            if not self.enabled(bridge_id) or bridge.alive:
                continue
            if not self.config.get("auto_restart", True):
                continue
            if time.monotonic() < bridge.restart_after:
                continue
            try:
                bridge.start()
            except Exception as exc:
                bridge.restart_after = time.monotonic() + 5.0
                app_log(f"auto-restart error {bridge_id}: {exc}")

    def restart(self, bridge_id: str) -> int:
        bridge = self.bridges[bridge_id]
        self.config.setdefault("enabled", {})[bridge_id] = True
        save_config(self.config)
        return bridge.restart()

    def restart_all(self) -> None:
        if not self.audio_router.alive:
            try:
                self.audio_router.start()
                self.wait_for_audio_ready()
            except Exception as exc:
                app_log(f"restart-all start error audio: {exc}")
        for bridge_id in self.bridges:
            if self.enabled(bridge_id):
                try:
                    self.bridges[bridge_id].restart()
                except Exception as exc:
                    app_log(f"restart error {bridge_id}: {exc}")

    def stop_all(self) -> None:
        for bridge in self.bridges.values():
            bridge.stop()
        self.audio_router.stop()

    def running_count(self) -> int:
        return sum(1 for bridge in self.bridges.values() if bridge.alive)

def bridge_toggle_label(enabled: bool) -> str:
    """Return an unambiguous label for a bridge enable toggle."""

    return "✓ 已启用" if enabled else "○ 已停用"


def audio_status_text(alive: bool, exit_code: int | None) -> str:
    if alive:
        return "语音驱动正常 · 普通按键和语音功能均可使用"
    if exit_code == 20:
        return "语音驱动未就绪 · 普通按键仍可使用 · 安装 VB-CABLE 后点“重启全部”"
    if exit_code is None:
        return "正在检测语音驱动 · 普通按键不受影响"
    return f"语音驱动异常（代码 {exit_code}）· 普通按键仍可使用"


def _start_control_listener(manager: BridgeManager) -> None:
    """Listen for the request of the program.

    The program asks for a bridge to be restarted, and it waits for the
    answer, so the request carries a number that comes back with it.
    """

    def listen() -> None:
        server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            if os.name == "nt" and hasattr(socket, "SIO_UDP_CONNRESET"):
                try:
                    server.ioctl(socket.SIO_UDP_CONNRESET, False)
                except OSError:
                    pass
            server.bind(("127.0.0.1", SHOW_PORT))
            server.settimeout(0.5)
            while True:
                try:
                    payload, peer = server.recvfrom(4096)
                except socket.timeout:
                    continue
                except ConnectionResetError:
                    continue
                answer = _answer_the_restart(manager, payload)
                if answer is not None:
                    server.sendto(json.dumps(answer).encode("utf-8"), peer)
        except OSError as exc:
            app_log(f"control listener warning: {exc}")
        finally:
            server.close()

    threading.Thread(target=listen, name="hub-control-listener", daemon=True).start()


def _answer_the_restart(
    manager: BridgeManager, payload: bytes
) -> dict[str, object] | None:
    """Restart a bridge when the program asks for it."""

    try:
        request = json.loads(payload.decode("utf-8", errors="ignore").strip())
    except (UnicodeError, json.JSONDecodeError):
        return None
    if not isinstance(request, dict):
        return None
    if request.get("op") != "restart":
        return None
    bridge_id = str(request.get("bridge") or "")
    request_id = str(request.get("request_id") or "")
    if not bridge_id or not request_id:
        return None
    if bridge_id not in manager.bridges:
        return {"ok": False, "request_id": request_id, "error": "unknown bridge"}
    try:
        pid = manager.restart(bridge_id)
    except Exception as exc:  # noqa: BLE001 - the answer carries the reason
        return {
            "ok": False,
            "request_id": request_id,
            "error": f"{type(exc).__name__}: {exc}",
        }
    return {"ok": True, "request_id": request_id, "pid": pid}


def run_internal_role(role: str, argv: list[str]) -> int:
    """Run one packaged worker or settings entry without starting the hub."""

    if role == "audio":
        from bridges.audio import audio_router

        return audio_router.main(argv)
    if role == "xiaomi-worker":
        from bridges.xiaomi import atvv_live_bridge

        return atvv_live_bridge.main(argv)
    if role == "xiaomi-hid-injector":
        from bridges.xiaomi import hid_tap_injector

        return hid_tap_injector.main(argv)
    if role == "aiglasses-bridge":
        # The bridge of the glasses is inside this program, so the
        # glasses work without the other project on the machine.
        import bridge_server

        return bridge_server.main(argv)
    if role == "xiaomi-settings":
        from bridges.xiaomi import xiaomi_settings

        return xiaomi_settings.main(argv)
    raise ValueError(f"未知内部角色: {role}")


def run_internal_role_safely(role: str, argv: list[str]) -> int:
    """Keep packaged background roles from showing PyInstaller tracebacks."""

    try:
        return run_internal_role(role, argv)
    except Exception as exc:
        app_log(f"internal role failed role={role} error={type(exc).__name__}: {exc}")
        print(
            f"INTERNAL ROLE FAILED role={role} error={type(exc).__name__}: {exc}",
            flush=True,
        )
        return 70


def main(argv: list[str] | None = None) -> int:
    arguments = list(sys.argv[1:] if argv is None else argv)
    if arguments[:1] == ["--role"]:
        if len(arguments) < 2:
            app_log("internal role missing")
            return 2
        role = arguments[1]
        if role not in INTERNAL_ROLES:
            app_log(f"未知内部角色: {role}")
            return 2
        return run_internal_role_safely(role, arguments[2:])
    if arguments:
        app_log(f"unsupported hub arguments: {arguments!r}")
        return 2
    if not acquire_single_instance():
        return 0
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    app_log(f"{APP_NAME} v{APP_VERSION} starting")
    cleanup_legacy_processes()
    config = load_config()
    manager = BridgeManager(config)
    manager.start_enabled()
    _start_control_listener(manager)
    # The window of the program is the React one, so the supervisor only
    # keeps the workers alive until the program ends.
    try:
        while True:
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    finally:
        manager.stop_all()
        app_log("hub stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
