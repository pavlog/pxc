"""Writing the user's files so that a crash cannot destroy them, and keeping a damaged one.
No Tk, no other PxC module."""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

BUSY_TRIES = 5  # Windows: another program (virus scanner, backup) holds the file for a moment


def _atomic(path: Path, write: Callable[[TextIO], object]) -> None:
    # a link (settings kept in a synced folder) stays a link: the file behind it is replaced
    path = Path(os.path.realpath(path))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            write(f)
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                pass
        for attempt in range(BUSY_TRIES):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:
                if attempt == BUSY_TRIES - 1:
                    raise
                time.sleep(0.05 * (attempt + 1))
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def atomic_write_text(path: Path, text: str) -> None:
    """Write through a temporary file in the same folder and os.replace: a crash leaves the old file or the new one,
    never half a file."""
    _atomic(path, lambda f: f.write(text))


def atomic_write_json(path: Path, data, indent: int = 1) -> None:
    """atomic_write_text for JSON; data that cannot be written leaves the old file alone too."""
    _atomic(path, lambda f: json.dump(data, f, indent=indent, ensure_ascii=False))


def keep_damaged(path: Path) -> Path:
    """Rename a damaged file to <name>.bad (.bad2, .bad3 ... when there is one already) and return the new path."""
    path = Path(path)
    n = 1
    while (bad := path.with_name(f"{path.name}.bad{n if n > 1 else ''}")).exists():
        n += 1
    path.rename(bad)
    return bad
