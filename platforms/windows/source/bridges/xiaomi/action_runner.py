"""Run a stored mapping action immediately and describe it.

The settings window uses this for two things:

* showing the program path of an application action in the manual row;
* the "test" button, which runs the selected button's action so the user
  can see the effect without pressing the remote.

The senders are injected so the behaviour can be tested without touching
the keyboard or the mouse.
"""

from __future__ import annotations

import time
from typing import Callable, Iterable, Mapping, Sequence


SenderMap = Mapping[str, Callable[..., object]]


def first_action(actions) -> dict | None:
    """Return the first action of a mapping entry."""

    if isinstance(actions, dict):
        return actions
    if isinstance(actions, (list, tuple)):
        for item in actions:
            if isinstance(item, dict):
                return item
    return None


def app_path_of(actions) -> str | None:
    """Return the program path of an application action, if there is one."""

    action = first_action(actions)
    if not action or str(action.get("type", "")) != "command":
        return None
    args = action.get("args") or []
    if not args:
        return None
    return str(args[0])


def action_summary(actions) -> str:
    """Describe a mapping action in one line."""

    action = first_action(actions)
    if not action:
        return "未设置"
    kind = str(action.get("type", "hotkey"))
    if kind == "command":
        path = app_path_of(actions)
        label = str(action.get("label") or "")
        if path and label:
            return f"打开应用：{label}（{path}）"
        if path:
            return f"打开应用：{path}"
        return label or "启动程序"
    if kind == "text":
        return f"输入文本：{action.get('text', '')}"
    if kind == "click":
        return f"点击 ({action.get('x', 0)}, {action.get('y', 0)})"
    if kind == "hotkey":
        keys = action.get("keys") or []
        return " + ".join(str(key).upper() for key in keys) or "未设置"
    if kind == "key":
        return str(action.get("key", ""))
    if kind == "mouse_wheel":
        return "鼠标滚轮上" if int(action.get("delta", 0)) > 0 else "鼠标滚轮下"
    return kind


def _default_sender() -> SenderMap:
    from bridges import raw_input_bridge

    from bridges.xiaomi import app_launcher as launcher

    return {
        "hotkey": raw_input_bridge.send_hotkey,
        "text": raw_input_bridge.send_text,
        "click": raw_input_bridge.send_click,
        "mouse_wheel": raw_input_bridge.send_mouse_wheel,
        "key": raw_input_bridge.send_vk,
        "command": launcher.start_application,
    }


def run_action(actions, sender: SenderMap | None = None) -> str:
    """Run a mapping action once and return a short description.

    Raises:
        ValueError: when the action cannot be run.
    """

    action = first_action(actions)
    if not action:
        raise ValueError("没有可执行的映射")
    kind = str(action.get("type", "hotkey"))
    senders = dict(sender or _default_sender())

    # The keys arrive at the window that has the focus.  When the action
    # has a place, the window of that place is brought to the front, so
    # the keys go there and not to the window of the application.
    target_x = action.get("target_x")
    target_y = action.get("target_y")
    if target_x is not None and target_y is not None:
        from bridges.raw_input_bridge import activate_window

        if not activate_window(
            str(action.get("target_class") or ""),
            str(action.get("target_title") or ""),
            str(action.get("target_process") or ""),
        ):
            # クリックは、その座標そのものなので、二重にはしない。
            if kind != "click":
                # The window is not known, so the place itself is clicked.
                senders["click"](int(target_x), int(target_y), "left")
        time.sleep(0.25)

    if kind == "hotkey":
        keys = [str(key) for key in action.get("keys") or []]
        if not keys:
            raise ValueError("快捷键为空")
        senders["hotkey"](keys)
        return action_summary(actions)
    if kind == "key":
        senders["key"](int(action.get("vk", 0)))
        return action_summary(actions)
    if kind == "text":
        senders["text"](str(action.get("text", "")))
        return action_summary(actions)
    if kind == "click":
        senders["click"](
            int(action.get("x", 0)),
            int(action.get("y", 0)),
            str(action.get("button", "left")),
        )
        return action_summary(actions)
    if kind == "mouse_wheel":
        senders["mouse_wheel"](int(action.get("delta", 0)))
        return action_summary(actions)
    if kind == "command":
        args = [str(value) for value in action.get("args") or []]
        if not args:
            raise ValueError("启动程序路径为空")
        senders["command"](args, action.get("cwd") or None)
        return action_summary(actions)
    raise ValueError(f"无法测试该动作类型：{kind}")
