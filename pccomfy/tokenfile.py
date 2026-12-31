"""Windows: only the user and the system may reach PhotoCraft's control token file.

PhotoCraft 0.25 refuses to start with a file that others can read (administrators too), and older versions made it with
the rights of its folder. No Tk."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

from .hostos import IS_WINDOWS

SYSTEM_SID = "S-1-5-18"
NO_WINDOW = 0x08000000


def protect(token: Path, run=subprocess.run) -> bool:
    """True when the rights were set; the token itself stays, so a PhotoCraft that runs keeps working with it."""
    if not IS_WINDOWS or not token.is_file():
        return False  # a missing one PhotoCraft makes itself, 0.25 with the right rights
    kw = {"capture_output": True, "text": True, "errors": "replace", "timeout": 15, "creationflags": NO_WINDOW}
    try:
        me = re.search(r"S-1-[\d-]+", run(["whoami", "/user", "/fo", "csv", "/nh"], check=False, **kw).stdout or "")
        if not me:
            return False
        grants = [f"*{me.group()}:F", f"*{SYSTEM_SID}:F"]
        return run(["icacls", str(token), "/inheritance:r", "/grant:r", *grants], check=False, **kw).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False  # PhotoCraft names the reason if it minds
