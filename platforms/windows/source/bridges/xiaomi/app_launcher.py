"""The application of a key is started in the whole screen (POC_027A).

A key that starts an application shows it in the whole screen, so the
user can work right away.  The same is done for every application, not
only for the one of the power key.
"""

from __future__ import annotations

import os
import subprocess
import threading
import time
from typing import Callable, Iterable


# The seconds that are waited for the window of a program that starts.
WINDOW_WAIT_SECONDS = 8.0

# The seconds between two looks for the window.
POLL_SECONDS = 0.25

# The times the window is looked at again, so a program that puts its
# window back is made big once more.
RECHECK_TIMES = 10

# The seconds between two of those looks.
RECHECK_SECONDS = 0.3


def program_name(arguments: Iterable[str]) -> str:
    """The name of the file of a program, in small letters.

    Only the file name is used, so a program is found no matter which
    folder it is in.
    """

    for argument in arguments:
        text = str(argument)
        if not text:
            continue
        return os.path.basename(text.replace("/", "\\")).lower()
    return ""


def starts_an_application(arguments: Iterable[str]) -> bool:
    """Tell whether the action starts an application.

    A program that runs with switches (`powershell.exe -Command ...`) is
    a command, so it is only run.  A program that runs with a file or a
    link (`notepad.exe notes.txt`) is an application, so it is shown in
    the whole screen and it is not started a second time.
    """

    items = [str(item) for item in arguments]
    if not items:
        return False
    for argument in items[1:]:
        if argument.startswith("-") or argument.startswith("/"):
            return False
    return True


def show_in_the_whole_screen(handle: int) -> bool:
    """Make the window as big as the screen.

    The taskbar stays, so the other programs are still reachable.
    """

    from bridges import raw_input_bridge

    return raw_input_bridge.maximize_window(handle)


def bring_to_the_front(handle: int) -> bool:
    """Bring the window in front of the others."""

    from bridges import raw_input_bridge

    return raw_input_bridge.bring_to_front(handle)


def window_of_the_program(
    program: str,
    processes: Callable[[str], list[int]] | None = None,
    window_of: Callable[[int], int] | None = None,
) -> int:
    """The window of a program that runs, when it has one.

    A program can have more than one process, and only one of them has
    the window that the user sees.
    """

    from bridges import raw_input_bridge

    find_processes = processes or raw_input_bridge.pids_of_the_program
    find_window = window_of or raw_input_bridge.window_of_process
    for pid in find_processes(program):
        handle = find_window(pid)
        if handle:
            return handle
    return 0


def maximize_the_window_when_it_appears(
    program: str,
    wait: Callable[[float], None] = time.sleep,
    timeout: float = WINDOW_WAIT_SECONDS,
    pid: int | None = None,
) -> bool:
    """Make the window of a program that starts as big as the screen.

    A program needs a moment to show its window, so the window is looked
    for a while.  The window of the program that was started is looked
    for first, so the window of another program with the same name is
    left alone.

    Some programs put their window back to the size they had, after they
    showed it.  So the window is looked at for a while longer, and it is
    made big again when the program put it back.
    """

    from bridges import raw_input_bridge

    deadline = time.monotonic() + timeout
    handle = 0
    while time.monotonic() < deadline:
        handle = _window_of_the_started_program(program, pid)
        if handle:
            break
        wait(POLL_SECONDS)
    if not handle:
        return False
    show_in_the_whole_screen(handle)
    # The program may put its window back, so it is made big again when
    # that happens.
    for _ in range(RECHECK_TIMES):
        wait(RECHECK_SECONDS)
        if not raw_input_bridge.is_zoomed(handle):
            show_in_the_whole_screen(handle)
    return True


def _window_of_the_started_program(program: str, pid: int | None) -> int:
    """The window of the program that was started, when it is there."""

    from bridges import raw_input_bridge

    if pid:
        handle = raw_input_bridge.window_of_process(pid)
        if handle:
            return handle
    return window_of_the_program(program)


def start_application(
    arguments: list[str],
    cwd: str | None = None,
    starter: Callable[..., object] | None = None,
) -> bool:
    """Start the application of the action, or bring the one that runs.

    A program that runs already is not started again, because a program
    with two copies of it is confusing.  Its window is made as big as the
    screen, so the user can work right away.

    A program that starts shows its window a little later, so the window
    is looked for in a thread of its own and made big when it is there.
    """

    if not arguments:
        return False
    if not starts_an_application(arguments):
        # A program with switches is a command, so it is always started.
        _start(arguments, cwd, starter)
        return True
    program = program_name(arguments)
    handle = window_of_the_program(program)
    if handle:
        bring_to_the_front(handle)
        return show_in_the_whole_screen(handle)
    pid = _start(arguments, cwd, starter)
    # The window of the program that starts is made big as well, so the
    # program looks the same whether it was running or not.  The window of
    # the program that was started is looked for first, so the window of
    # another program with the same name is left alone.
    threading.Thread(
        target=maximize_the_window_when_it_appears,
        args=(program,),
        kwargs={"pid": pid},
        name="mivibe-maximize-window",
        daemon=True,
    ).start()
    return True


def _start(
    arguments: list[str],
    cwd: str | None,
    starter: Callable[..., object] | None,
) -> int | None:
    """Start the program of the action and give back its number."""

    if starter is None:
        process = subprocess.Popen(list(arguments), cwd=cwd or None)
        return process.pid
    started = starter(list(arguments), cwd=cwd or None)
    return getattr(started, "pid", None)
