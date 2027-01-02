"""The AI glasses of POC_028 seen from MiVibeRemote (POC_027A).

The glasses keep their own settings in ``%APPDATA%\\AIGlasses\\config.json``
and their pictures in the folder the settings name.  This module reads
both, and it asks the bridge of the glasses first, so the glasses stay
the master of their own data.
"""

from __future__ import annotations

from datetime import datetime
import json
import logging
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from typing import Any

log = logging.getLogger("mivibe.glass_bridge")
_CONFIG_LOCK = threading.Lock()
_OFFLINE_LOCK = threading.Lock()


# The port the bridge of the glasses answers on.
GLASS_API_PORT = 8765
# The bridge of the glasses answers on this port.
GLASS_API_BASE = f"http://127.0.0.1:{GLASS_API_PORT}"
# The pictures are big, so the list only carries the meta data.
THUMBNAIL_EDGE = 320
# The kinds of the pictures that the glasses take.
KINDS = ("ble", "fullres", "ocr", "live", "photo")
# The name of a picture carries the time of the shot: ble_20261226_022501.jpg
NAME_PATTERN = re.compile(
    r"^(?P<kind>[a-z_]+?)_(?P<stamp>\d{8}_\d{6})\.(?:jpg|jpeg)$", re.IGNORECASE
)


# 橋が秘密を隠すときの形（橋の HIDDEN と同じ）。
HIDDEN = "********"

def config_path() -> Path:
    """The file with the settings of the glasses."""

    app_data = Path(os.environ.get("APPDATA", str(Path.home())))
    return app_data / "AIGlasses" / "config.json"


def log_directory() -> Path:
    """The folder where the bridge of the glasses keeps its log.

    The bridge writes its own words into its own folder, so the state
    screen can show them beside the logs of the program.
    """

    app_data = Path(os.environ.get("APPDATA", str(Path.home())))
    return app_data / "AIGlasses" / "logs"


def captures_dir(config: dict | None = None) -> Path:
    """The folder with the pictures of the glasses."""

    if config is None:
        config = read_config()
    agent = config.get("agent") if isinstance(config, dict) else None
    configured = ""
    if isinstance(agent, dict):
        configured = str(agent.get("save_captures_dir") or "")
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[5] / "AIGlasses" / "captures"


def capture_kind(name: str) -> str:
    """The kind of the picture, told from its name."""

    match = NAME_PATTERN.match(str(name or ""))
    if match is None:
        return ""
    kind = match.group("kind").casefold()
    return kind if kind in KINDS else ""


def capture_taken_at(name: str) -> str:
    """The time of the shot, told from its name.

    It is the time the shot started, so it is earlier than the time the
    file was written.  The EXIF cannot be used, because the pictures that
    were made clearer for the writing have no EXIF at all.
    """

    match = NAME_PATTERN.match(str(name or ""))
    if match is None:
        return ""
    try:
        moment = datetime.strptime(match.group("stamp"), "%Y%m%d_%H%M%S")
    except ValueError:
        return ""
    return moment.strftime("%Y-%m-%dT%H:%M:%S")


def read_schema() -> dict:
    """The shape of the settings of the glasses.

    The bridge is asked first, because the glasses are the master of
    their own settings.  The local copy is used while the bridge does
    not answer, so the window can still be drawn.
    """

    remote = _ask_json("/schema")
    if isinstance(remote, dict) and remote.get("fields"):
        remote["source"] = "bridge"
        return remote
    from standalone import glass_schema

    local = glass_schema.local_schema()
    local["source"] = "local"
    return local


def read_config_file() -> dict:
    """Read the settings of the glasses from the file.

    The file holds the secrets as they are.  The answer of the bridge
    hides them, so this is the one that is used to write.
    """

    path = config_path()
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError:
        return {}
    try:
        loaded = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return loaded if isinstance(loaded, dict) else {}


def read_config() -> dict:
    """Read the settings of the glasses.

    The bridge of the glasses is asked first.  When it does not answer,
    the file is read, so the settings are visible even when the glasses
    are not running.
    """

    remote = _ask_json("/config")
    if isinstance(remote, dict) and remote and "__refused__" not in remote:
        return remote
    return read_config_file()


def glasses_address(config: dict | None = None) -> str:
    """The address of the AI glasses, as they say it.

    The file of the glasses is the master of their settings, so it is
    read here and not asked for over the network.
    """

    if config is None:
        config = read_config_file()
    glasses = config.get("glasses") if isinstance(config, dict) else None
    if isinstance(glasses, dict):
        return str(glasses.get("address") or "").strip()
    return ""


def write_config(changes: dict) -> dict:
    """Write the settings of the glasses safely with a lock and unique temp file.

    Only the keys that are given are changed, so the settings that the
    glasses do not know yet are kept.
    """

    if not isinstance(changes, dict):
        return read_config()
    with _CONFIG_LOCK:
        path = config_path()
        file_exists = path.is_file()
        current = read_config_file()
        if file_exists and not current:
            try:
                raw_txt = path.read_text(encoding="utf-8")
            except OSError as exc:
                log.warning("Refusing to overwrite unreadable config.json: %s", exc)
                return {"ok": False, "error": f"config.json を読み取れなかったため上書きを中止しました: {exc}"}
            try:
                parsed_raw = json.loads(raw_txt) if raw_txt.strip() else {}
                if isinstance(parsed_raw, dict) and parsed_raw:
                    current = parsed_raw
            except json.JSONDecodeError:
                # Explicitly corrupt JSON: allow recovery write (existing behavior/contract).
                current = {}
        # 画面は「********」を返してくる。橋が答えないときにそれを
        # 書くと、**本当のパスワードが消える**。だから先に戻す。
        changes = _restore_the_secrets(current, changes)
        merged = _merge(current, changes)
        remote = _ask_json("/config", payload=merged, method="POST")
        if isinstance(remote, dict) and remote and "__refused__" not in remote:
            return remote
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(json.dumps(merged, indent=2, ensure_ascii=False) + "\n")
                os.replace(tmp_name, path)
            except Exception:
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
        except OSError as exc:
            log.warning("Failed writing config.json: %s", exc)
            return {"ok": False, "error": f"設定保存に失敗しました: {exc}"}
        return merged


def _restore_the_secrets(current: dict, changes: dict) -> dict:
    """Put the real secrets back where the screen sent the mask.

    The bridge hides the secrets as ``********``.  The screen sends
    that back when it writes one setting.  If the bridge does not
    answer, the mask would be written to the file and the real
    password would be lost for good.
    """

    restored: dict = {}
    for key, value in changes.items():
        if isinstance(value, dict):
            old = current.get(key)
            old = old if isinstance(old, dict) else {}
            restored[key] = _restore_the_secrets(old, value)
            continue
        if value == HIDDEN:
            # 隠されていた値は、ファイルに残っているものを使う。
            old = current.get(key)
            restored[key] = old if old is not None else value
            continue
        restored[key] = value
    return restored


def _merge(current: dict, changes: dict) -> dict:
    """Put the changes into the settings, keeping the other keys."""

    merged = dict(current)
    for key, value in changes.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _merge(merged[key], value)
        else:
            merged[key] = value
    return merged


def list_captures(config: dict | None = None) -> list[dict]:
    """Return the pictures of the glasses with their meta data."""

    remote = _ask_json("/captures")
    if isinstance(remote, dict):
        # The bridge may wrap the list in an object.
        remote = remote.get("captures")
    if isinstance(remote, list) and remote:
        return [_with_kind_and_time(item) for item in remote if isinstance(item, dict)]
    folder = captures_dir(config)
    entries: list[dict] = []
    try:
        paths = sorted(folder.glob("*.jpg"))
    except OSError:
        return entries
    for path in paths:
        try:
            stat = path.stat()
        except OSError:
            continue
        entries.append(
            {
                "name": path.name,
                "bytes": stat.st_size,
                "modified": stat.st_mtime,
                "width": 0,
                "height": 0,
                "kind": capture_kind(path.name),
                "taken_at": capture_taken_at(path.name),
            }
        )
    return entries


def filter_captures(
    entries: list[dict],
    kind: str = "",
    date_from: str = "",
    date_to: str = "",
    order: str = "newest",
) -> list[dict]:
    """The pictures that the user asked for, in the order the user asked for.

    The date is the time of the shot, which is told by the name of the
    picture.  An empty date means that there is no limit.
    """

    wanted_kind = str(kind or "").strip().casefold()
    if wanted_kind not in KINDS:
        wanted_kind = ""
    start = str(date_from or "").strip()
    end = str(date_to or "").strip()
    if start and end and start > end:
        # The start is after the end, so the period means nothing and
        # everything is shown.
        start = ""
        end = ""

    kept: list[dict] = []
    for entry in entries:
        if wanted_kind and entry.get("kind") != wanted_kind:
            continue
        day = str(entry.get("taken_at") or "")[:10]
        if (start or end) and not day:
            # The name does not tell the time, so it cannot be found by a
            # date.  It is still shown when no date is asked for.
            continue
        if start and day and day < start:
            continue
        if end and day and day > end:
            continue
        kept.append(entry)

    reverse = str(order or "newest").strip().casefold() != "oldest"
    kept.sort(key=lambda item: str(item.get("taken_at") or ""), reverse=reverse)
    return kept


def _with_kind_and_time(entry: dict) -> dict:
    """Add the kind and the time of the shot to a picture from the bridge."""

    item = dict(entry)
    name = str(item.get("name") or "")
    item.setdefault("kind", capture_kind(name))
    item.setdefault("taken_at", capture_taken_at(name))
    return item


def _is_packaged() -> bool:
    """Whether the program is the packaged one.

    In the packaged program there is no other project on the machine,
    so the bridge of the glasses is inside the program itself.
    """

    return bool(getattr(sys, "frozen", False))


def bridge_python() -> Path:
    """The program that runs the bridge of the glasses.

    The bridge belongs to the project of the glasses, and it needs the
    libraries of that project, so its own program is used.
    """

    return bridge_program().parent / ".venv" / "Scripts" / "python.exe"


def bridge_command() -> list[str]:
    """The command that starts the bridge of the glasses.

    In the packaged program the bridge is one of the roles of the
    program itself, so the same program is started with that role.
    """

    if _is_packaged():
        return [
            sys.executable,
            "--role",
            "aiglasses-bridge",
            "--port",
            str(GLASS_API_PORT),
        ]
    return [
        str(bridge_python()),
        str(bridge_program()),
        "--port",
        str(GLASS_API_PORT),
    ]


def _may_start_the_bridge() -> bool:
    """Tell whether the bridge of the glasses may be started.

    The bridge is started once in a while, so the answer comes right
    away when the bridge is down.
    """

    global _started_at
    now = time.monotonic()
    if now - _started_at < _START_SECONDS:
        return False
    _started_at = now
    return True


def bridge_program() -> Path:
    """The program of the bridge of the glasses.

    The bridge belongs to the project of the glasses, so it is looked
    for there.
    """

    return Path(__file__).resolve().parents[5] / "AIGlasses" / "bridge_server.py"


def _startup_ble_check_enabled() -> bool:
    """Read MiVibeRemote's startup BLE check toggle (defaults to True)."""
    try:
        from bridges.xiaomi.xiaomi_config import CONFIG_PATH

        if CONFIG_PATH.is_file():
            raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            if isinstance(raw, dict) and raw.get("glasses_startup_ble_check") is False:
                return False
    except Exception:  # noqa: BLE001 - keep startup resilient
        pass
    return True


def _start_the_bridge() -> None:
    """Start the bridge of the glasses, when it is not there.

    The bridge is started once in a while, so the answer comes right
    away when the bridge is down.
    """

    command = bridge_command()
    if not _is_packaged() and not Path(command[1]).is_file():
        return
    env = os.environ.copy()
    if not _startup_ble_check_enabled():
        env["AIGLASSES_SKIP_STARTUP_CHECK"] = "1"
    try:
        subprocess.Popen(
            command,
            cwd=str(Path(command[0]).parent),
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except Exception:  # noqa: BLE001 - the glasses are a bonus
        return
    _wait_for_the_bridge()


def _wait_for_the_bridge() -> None:
    """Wait until the bridge of the glasses answers.

    The bridge needs a moment to start, so it is waited for.
    """

    for _ in range(20):
        time.sleep(0.25)
        try:
            with urllib.request.urlopen(
                f"{GLASS_API_BASE}/battery", timeout=2.0
            ) as response:
                response.read()
            return
        except (urllib.error.URLError, OSError, ValueError):
            continue


def battery(fresh: bool = False, watch: bool = False) -> dict:
    """The battery of the glasses, in percent.

    The glasses are asked over Bluetooth through their bridge, so it
    takes a moment.  When they do not answer, the reason is returned.

    A fresh reading asks the glasses even when the bridge has the
    answer already, so the user can ask for a new one with a click.
    When ``watch`` is true, the bridge returns its cached value
    immediately and refreshes in the background if older than ~20s.
    """

    if fresh:
        path = "/battery?fresh=1"
    elif watch:
        path = "/battery?watch=1"
    else:
        path = "/battery"
    answer = _ask_json(path, timeout=20.0, ignore_the_cache=(fresh or watch))
    if answer is None and _may_start_the_bridge():
        # The bridge of the glasses was not there, so it is started and
        # the answer is asked again.  The user does not have to start it
        # by hand.
        _start_the_bridge()
        answer = _ask_json(path, timeout=20.0, ignore_the_cache=True)
    if isinstance(answer, dict) and answer.get("data") is not None:
        answer = answer.get("data")
    if not isinstance(answer, dict):
        return {"battery": None, "error": "the glasses did not answer", "bluetooth": False}
    return {
        "battery": answer.get("battery"),
        "charging": answer.get("charging")
        if isinstance(answer.get("charging"), bool)
        else None,
        "error": str(answer.get("error") or ""),
        # 電池と接続は別物。電池が読めなくても、グラスはそこにいる。
        "bluetooth": bool(answer.get("bluetooth")),
    }


def connect_glasses_wifi() -> dict:
    """Open the Wi-Fi of the glasses and join it.

    The glasses answer over Bluetooth, and their pictures come over
    Wi-Fi, so the network is opened and this machine joins it.
    """

    # The glasses' network is opened, the card that sees it is looked
    # for and this machine joins it.  That takes a while, so the wait is
    # long.
    answer = _ask_json(
        "/wifi/connect", payload={}, method="POST", timeout=180.0, ignore_the_cache=True
    )
    if isinstance(answer, dict) and answer.get("data") is not None:
        answer = answer.get("data")
    if not isinstance(answer, dict) or not answer:
        return {
            "ok": False,
            "ssid": "",
            "interface": "",
            "error": "AIグラスのブリッジが答えません（起動していますか）",
        }
    return answer


def disconnect_glasses_wifi() -> dict:
    """Leave the Wi-Fi of the glasses, and close it there."""

    answer = _ask_json(
        "/wifi/disconnect", payload={}, method="POST", timeout=60.0, ignore_the_cache=True
    )
    if isinstance(answer, dict) and answer.get("data") is not None:
        answer = answer.get("data")
    if not isinstance(answer, dict) or not answer:
        return {
            "ok": False,
            "error": "AIグラスのブリッジが答えません（起動していますか）",
        }
    return answer


def wifi_state(force: bool = False, watch: bool = False) -> dict:
    """The state of the Wi-Fi of the glasses, as the bridge tells it.

    The picture of the glasses comes over Wi-Fi, so the state of that
    Wi-Fi tells whether the picture can come.

    A forced state asks the glasses over Bluetooth as well, so the
    answer is fresh.

    A watched state tells the bridge that the screen is open, so the
    bridge asks the glasses again soon.  Without it the bridge waits
    for the sleep time (half an hour), and the screen would say "not
    connected" for half an hour while the glasses are in fact there.
    """

    # 網が切り替わるときに netsh は時間がかかる。だから少し長く待つ。
    if force:
        path = "/wifi?force=1"
    elif watch:
        path = "/wifi?watch=1"
    else:
        path = "/wifi"
    answer = _ask_json(path, method="GET", timeout=30.0)
    if isinstance(answer, dict) and answer.get("data") is not None:
        answer = answer.get("data")
    if not isinstance(answer, dict):
        return {
            "interface": "",
            "ssid": "",
            "ip": "",
            "ap_host": "",
            "connected": False,
            "bluetooth_connected": False,
            "error": "AIグラスのブリッジが答えません（起動していますか）",
        }
    return answer


def try_glass(path: str, payload: dict | None = None, timeout: float = 90.0) -> dict:
    """Ask the bridge to try one thing of the glasses.

    The bridge takes the picture and asks the agent, so the program only
    asks the bridge.  A button the user pressed always asks, even when
    the bridge was away a moment ago.
    """

    answer = _ask_json(
        path,
        payload=payload if payload is not None else {},
        method="POST",
        timeout=timeout,
        ignore_the_cache=True,
    )
    if isinstance(answer, dict) and answer.get("data") is not None:
        answer = answer.get("data")
    if isinstance(answer, dict) and answer.get("__refused__"):
        # 断られたのは結果ではない。呼んだ側は「答えが無い」として扱う。
        return {}
    return answer if isinstance(answer, dict) else {}


def test_agent() -> dict:
    """Try the program of the LLM of the glasses.

    The answer of the bridge says what happened, so the screen can show
    it as it is.
    """

    answer = _ask_json(
        "/agent/test", payload={}, method="POST", timeout=60.0, ignore_the_cache=True
    )
    if isinstance(answer, dict) and answer.get("data") is not None:
        answer = answer.get("data")
    if isinstance(answer, dict) and answer.get("__refused__"):
        # 断られたのは結果ではない。呼んだ側は「答えが無い」として扱う。
        return {}
    return answer if isinstance(answer, dict) else {}


def delete_captures(names: list[str]) -> tuple[list[str], list[str]]:
    """Delete many pictures at once.

    The names that are not there are reported, so the caller can tell
    what was left.
    """

    deleted: list[str] = []
    missing: list[str] = []
    for name in names:
        if delete_capture(str(name)):
            deleted.append(str(name))
        else:
            missing.append(str(name))
    return deleted, missing


def capture_path(name: str) -> Path | None:
    """The file of a picture, when the name is safe."""

    if not name or "/" in name or "\\" in name or name.startswith("."):
        return None
    folder = captures_dir()
    candidate = (folder / name).resolve()
    try:
        candidate.relative_to(folder.resolve())
    except ValueError:
        return None
    return candidate if candidate.is_file() else None


def delete_capture(name: str) -> bool:
    """Remove a picture of the glasses."""

    path = capture_path(name)
    if path is None:
        return False
    try:
        path.unlink()
    except OSError:
        return False
    return True


def full_picture(name: str) -> bytes | None:
    """The picture as it is, without making it small.

    The list shows small pictures, so it is quick.  The picture that is
    opened has to be the real one, or the details are blurry.
    """

    path = capture_path(name)
    if path is None:
        return None
    try:
        return path.read_bytes()
    except OSError:
        return None


def thumbnail(name: str) -> bytes | None:
    """A small picture for the gallery."""

    path = capture_path(name)
    if path is None:
        return None
    try:
        from PIL import Image

        with Image.open(path) as image:
            image.thumbnail((THUMBNAIL_EDGE, THUMBNAIL_EDGE))
            if image.mode != "RGB":
                image = image.convert("RGB")
            import io

            buffer = io.BytesIO()
            image.save(buffer, format="JPEG", quality=82)
            return buffer.getvalue()
    except Exception:  # noqa: BLE001 - the picture itself is the fallback
        try:
            return path.read_bytes()
        except OSError:
            return None


# When the bridge of the glasses does not answer, the file is read
# instead.  The bridge is asked again after this time, so it is noticed
# when it starts.
_OFFLINE_SECONDS = 5.0
_offline_until = 0.0
# The seconds between two starts of the bridge of the glasses.
_START_SECONDS = 60.0
_started_at = -3600.0


def _refused_error(answer: Any, fallback: str) -> str:
    if isinstance(answer, dict) and answer.get("__refused__"):
        raw = str(answer.get("error") or "")
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, dict) and parsed.get("error"):
                return str(parsed["error"])
        except Exception:  # noqa: BLE001
            pass
        if raw:
            return raw
    return fallback


def _ask_json(
    path: str,
    payload: dict | None = None,
    method: str = "GET",
    timeout: float = 2.0,
    ignore_the_cache: bool = False,
) -> Any:
    """Ask the bridge of the glasses, when it answers.

    When the bridge was not there a moment ago, it is not asked again
    for a while, so the answer comes right away.
    """

    global _offline_until
    with _OFFLINE_LOCK:
        offline_now = time.monotonic() < _offline_until
    if not ignore_the_cache and offline_now:
        return None
    url = f"{GLASS_API_BASE}{path}"
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
        with _OFFLINE_LOCK:
            _offline_until = 0.0
    except urllib.error.HTTPError as exc:
        # The bridge **answered**, it just said no.  That is not the same
        # as the bridge being down, so clear any offline backoff.
        with _OFFLINE_LOCK:
            _offline_until = 0.0
        try:
            detail = exc.read().decode("utf-8", errors="replace")
        except Exception:  # noqa: BLE001 - the body may be gone
            detail = ""
        return {
            "error": detail or f"HTTP {exc.code}",
            "status": exc.code,
            # 「橋が断った」の印。設定や結果として扱ってはいけない。
            "__refused__": True,
        }
    except (urllib.error.URLError, OSError, ValueError) as exc:
        # Only arm the global offline backoff when the bridge is genuinely
        # unreachable (connection refused / network error), NOT on transient
        # read timeouts while a capture or Wi-Fi join is busy.
        if isinstance(exc, (TimeoutError,)):
            return None
        reason = getattr(exc, "reason", None)
        if isinstance(reason, TimeoutError):
            return None
        if isinstance(exc, (ConnectionRefusedError, urllib.error.URLError)):
            with _OFFLINE_LOCK:
                _offline_until = time.monotonic() + _OFFLINE_SECONDS
        return None
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None


def live_status() -> dict:
    """State of the Gemini Live sidecar and local Hi, MiuMiu wakeup."""

    answer = _ask_json("/live/status", method="GET", timeout=5.0)
    if isinstance(answer, dict) and answer and "__refused__" not in answer:
        return answer
    return {
        "ok": False,
        "enabled": False,
        "ws_url": "ws://127.0.0.1:8766/live",
        "ws_running": False,
        "status": "offline",
        "wakeup_enabled": False,
        "remote_voice_active": False,
        "remote_voice_source": "",
        "mic_name": "",
        "mic_fallback": False,
        "api_key_configured": False,
    }


def live_usage() -> dict:
    """Estimated daily Gemini Live API cost and circuit-breaker state."""

    answer = _ask_json("/live/usage", method="GET", timeout=5.0)
    if isinstance(answer, dict) and answer and "__refused__" not in answer:
        return answer
    return {
        "ok": False,
        "session_usd": 0.0,
        "daily_usd": 0.0,
        "daily_budget_usd": 0.50,
        "blocked": False,
        "turns": 0,
        "images": 0,
    }


def wakeup_toggle(enabled: bool) -> dict:
    """Turn local Hi, MiuMiu wakeup standby on or off."""

    answer = _ask_json(
        "/live/wakeup",
        payload={"enabled": bool(enabled)},
        method="POST",
        timeout=5.0,
        ignore_the_cache=True,
    )
    if isinstance(answer, dict) and answer and "__refused__" not in answer:
        return answer
    return {
        "ok": False,
        "wakeup_enabled": False,
        "error": _refused_error(answer, "AIグラスのブリッジが答えません（起動していますか）"),
    }


def live_test() -> dict:
    """Verify the configured Gemini Live API key via the glasses bridge."""

    answer = _ask_json(
        "/live/test",
        payload={},
        method="POST",
        timeout=15.0,
        ignore_the_cache=True,
    )
    if isinstance(answer, dict) and answer and "__refused__" not in answer:
        return answer
    return {
        "ok": False,
        "model": "",
        "latency_ms": 0,
        "error": _refused_error(answer, "AIグラスのブリッジが答えません（起動していますか）"),
        "code": "offline",
    }


def live_audio_devices() -> dict:
    """List real audio input/output devices from the glasses bridge."""

    answer = _ask_json("/live/audio-devices", method="GET", timeout=5.0)
    if isinstance(answer, dict) and answer.get("ok") and "__refused__" not in answer:
        return answer
    return {"ok": False, "inputs": [], "outputs": []}


def live_start(trigger: str = "auto_connect") -> dict:
    """Start Gemini Live immediately via the glasses bridge."""

    answer = _ask_json(
        "/live/start",
        payload={"trigger": trigger},
        method="POST",
        timeout=8.0,
        ignore_the_cache=True,
    )
    if isinstance(answer, dict) and answer and "__refused__" not in answer:
        return answer
    return {
        "ok": False,
        "status": "offline",
        "error": _refused_error(answer, "AIグラスのブリッジが答えません（起動していますか）"),
    }


def live_stop() -> dict:
    """Stop any active Gemini Live session (including wakeword/auto_connect sessions)."""

    answer = _ask_json(
        "/live/stop",
        payload={},
        method="POST",
        timeout=5.0,
        ignore_the_cache=True,
    )
    if isinstance(answer, dict) and answer and "__refused__" not in answer:
        return answer
    return {
        "ok": False,
        "status": "offline",
        "error": _refused_error(answer, "AIグラスのブリッジが答えません（起動していますか）"),
    }


def live_reconnect() -> dict:
    """Reconnect active Gemini Live session keeping context while applying new voice/persona."""

    answer = _ask_json(
        "/live/reconnect",
        payload={},
        method="POST",
        timeout=8.0,
        ignore_the_cache=True,
    )
    if isinstance(answer, dict) and answer and "__refused__" not in answer:
        return answer
    return {
        "ok": False,
        "status": "offline",
        "error": _refused_error(answer, "AIグラスのブリッジが答えません（起動していますか）"),
    }


def system_reset() -> dict:
    """Reset AI glasses Live/wakeup/suppression/BLE-hold/caches without deleting settings."""

    answer = _ask_json(
        "/live/reset",
        payload={},
        method="POST",
        timeout=10.0,
        ignore_the_cache=True,
    )
    if isinstance(answer, dict) and answer and "__refused__" not in answer:
        return answer
    return {
        "ok": False,
        "error": _refused_error(answer, "AIグラスのブリッジが答えません（起動していますか）"),
    }
