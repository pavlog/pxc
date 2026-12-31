"""PhotoCraft's File > Open Recent without PxC's own exchange files.

Every result comes into PhotoCraft as a file that is opened and closed again, and PhotoCraft lists each file it opens.
There is no command that places a result without opening it, so the list is put right afterwards."""

from __future__ import annotations

import re
from contextlib import contextmanager

from .photocraft import PhotoCraftError

KEY = "fileHandling.recentFiles"
_OWN = re.compile(r"pcc-[^\\/]+\.png", re.IGNORECASE)


def _own(path: str, folder: str) -> bool:
    """An exchange file of PxC: `pcc-….png` directly in a folder of the exchange folder's name (the system may spell the
    way to it differently, e.g. /private/var on macOS)."""
    parts = re.split(r"[\\/]", path)
    return len(parts) > 1 and parts[-2].lower() == folder.lower() and bool(_OWN.fullmatch(parts[-1]))


def cleaned(before: list[str], now: list[str], folder: str) -> list[str]:
    """`now` without PxC's files, and at its end the user's files that those pushed off the end of `before`."""
    pushed_out: list[str] = []
    for path in reversed(before):
        if path in now:
            break
        pushed_out.insert(0, path)
    return [p for p in now + pushed_out if not _own(p, folder)]


def read(pc) -> "list[str] | None":
    """The list, newest first; None when PhotoCraft does not tell (then it stays as it is)."""
    if pc.headless:
        return None
    try:
        got = pc.execute("prefs.get", {"path": KEY})
    except PhotoCraftError:
        return None
    return got if isinstance(got, list) and all(isinstance(p, str) for p in got) else None


@contextmanager
def kept_clean(pc, folder: str):
    """What is opened inside the block does not stay on the list. Never stops a run."""
    before = read(pc)
    try:
        yield
    finally:
        now = read(pc) if before is not None else None
        want = cleaned(before, now, folder) if now is not None else None
        if want != now:
            try:
                pc.execute("prefs.set", {"path": KEY, "value": want})
            except PhotoCraftError:
                pass  # the list only looks untidy: the result is in place
