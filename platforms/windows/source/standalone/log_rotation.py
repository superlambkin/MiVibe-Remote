"""Keep the log files small.

The program writes a line every few seconds, so the log grows for ever
without this.  The newest part is kept, because that is what tells what
happened.

The file is made smaller in place, so the program that has it open (the
worker whose words go into it) keeps writing into the same file.
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path

# The limit of one log file.
MAX_BYTES = 2 * 1024 * 1024
# How much of the newest part is kept when the file is made small.
KEEP_BYTES = 256 * 1024
# How many old files are kept beside the new one.
BACKUP_COUNT = 3


def trim_the_log(
    path: Path,
    max_bytes: int | None = None,
    keep_bytes: int | None = None,
) -> bool:
    """Make the log small again, and keep the newest part.

    Returns True when the file was made small.
    """

    target = Path(path)
    keep = max(0, int(KEEP_BYTES if keep_bytes is None else keep_bytes))
    limit = max(0, int(MAX_BYTES if max_bytes is None else max_bytes))
    try:
        with target.open("r+b") as stream:
            stream.seek(0, os.SEEK_END)
            size = stream.tell()
            if size <= limit:
                return False
            start = max(0, size - keep)
            stream.seek(start)
            newest = stream.read()
            stream.seek(0)
            stream.write(newest)
            stream.truncate()
        return True
    except OSError:
        # A log that cannot be made small is not a reason to stop.
        return False


def rotating_handler(
    path: Path,
    max_bytes: int | None = None,
    backup_count: int | None = None,
) -> logging.Handler:
    """A handler of ``logging`` that keeps the log small.

    The old file is moved aside when the limit is reached, so a few of
    the old ones are kept beside the new one.
    """

    target = Path(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return RotatingFileHandler(
        target,
        maxBytes=max(1, int(MAX_BYTES if max_bytes is None else max_bytes)),
        backupCount=max(0, int(BACKUP_COUNT if backup_count is None else backup_count)),
        encoding="utf-8",
    )
