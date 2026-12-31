"""Shared detection of "a test script started by hand" (`python tests/<name>.py`), used by the two guards that keep a test
away from the user's real things: comfy.real_comfy_blocked (port 8188) and config (the real data/ folder, see isolate_home).
Imports nothing heavy, so config.py can use it. The real app never runs a script from a folder called tests."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path


_seen_test_code = False  # once test code was seen on the stack, the whole process counts as a test (worker threads too)


def _is_test_file(name) -> bool:
    try:
        p = Path(name).resolve()
    except (OSError, ValueError, TypeError):
        return False
    return p.parent.name == "tests" and p.suffix == ".py" and not p.name.startswith("live_")


def is_test_script() -> bool:
    """True when the main script lives in a folder named `tests` and is not a manual `live_*.py` check, or when code from such
    a file is on the call stack: a helper script elsewhere that runs a test (runpy, import) is a test too. On 14.11.2026 two
    helper scripts in the scratchpad ran tests/test_batch_gui.py through runpy; argv[0] was not in tests/, so they used the
    real data/ folder and overwrote settings.json and state.json. Once seen, it stays True for the process."""
    global _seen_test_code
    if _seen_test_code:
        return True
    try:
        main = sys.argv[0]
    except IndexError:
        main = ""
    if _is_test_file(main):
        _seen_test_code = True
        return True
    if Path(main).name.startswith("live_"):  # a manual live check started directly: its helpers in tests/ are not tests
        return False
    f = sys._getframe(1)
    while f is not None:
        if _is_test_file(f.f_code.co_filename):
            _seen_test_code = True
            return True
        f = f.f_back
    return False


def from_tests_folder() -> bool:
    """True for every script started from a folder named `tests`, the manual `live_*.py` checks included. Those copy the
    real settings (with "Start ComfyUI when PxC starts") and point a dry run at a dead port, so their window started the
    user's ComfyUI a second time. A probe script elsewhere that imports one of them does the same, so a module loaded
    from this repo's own tests folder counts too (not any folder of that name: numpy loads files from one)."""
    main = sys.argv[0] if getattr(sys, "argv", None) else ""
    return Path(main).resolve().parent.name == "tests" or _repo_tests_loaded() or is_test_script()


def may_save_to(folder) -> bool:
    """False when a script from the tests folder (`live_*.py` too) would save outside the temp folder by itself:
    those copy the real settings, and the user's save folder filled up with made-up pictures."""
    if not from_tests_folder():
        return True
    return Path(tempfile.gettempdir()).resolve() in Path(folder).resolve().parents


def is_pxc_itself() -> bool:
    """True when the main script is PxC: pxc.pyw (every shortcut, menu entry and pxc.sh) or ``python -m pccomfy``. Probe
    scripts that opened the window with the user's own settings started ComfyUI again and again; a list of what may
    start it cannot miss one."""
    main = Path(sys.argv[0] if getattr(sys, "argv", None) else "")
    return main.name.lower() == "pxc.pyw" or (main.name == "__main__.py" and main.resolve().parent.name == "pccomfy")


def _repo_tests_loaded() -> bool:
    own = os.path.normcase(str(Path(__file__).resolve().parent.parent / "tests"))
    files = [getattr(m, "__file__", None) for m in list(sys.modules.values())]
    return any(isinstance(f, str) and os.path.normcase(os.path.dirname(os.path.abspath(f))) == own for f in files)


DEAD_PORT = 1  # the tests' "nothing listens here" port for ComfyUI and PhotoCraft (49 test files, 24.11.)
_LOCAL = {"127.0.0.1", "localhost", "::1"}
_patched = False


def dead_port_fails_fast() -> None:
    """In a test script, a connection to the local DEAD_PORT fails at once, as it does on Linux. Windows tries a refused
    local port for about 2 s before it gives up, so every window test that pointed ComfyUI and PhotoCraft at port 1 waited
    4 s or more per start (tempo plan T5, 24.11.). Same error type (ConnectionRefusedError), so the plugin takes the same
    path; other ports and the real app are untouched."""
    global _patched
    if _patched or not is_test_script():
        return
    import socket

    original = socket.create_connection

    def create_connection(address, *args, **kwargs):
        host, port = address[0], address[1]
        if port == DEAD_PORT and str(host).lower() in _LOCAL:
            raise ConnectionRefusedError(10061, "refused at once (testguard.DEAD_PORT)")
        return original(address, *args, **kwargs)

    socket.create_connection = create_connection
    _patched = True


def isolate_home() -> None:
    """Called by config before its paths are computed. A test script without PCCOMFY_HOME gets a fresh throw-away folder
    (so a hand run never reads or overwrites the real data/: settings, state, queue). Not for live_*.py (they read the real
    config.toml on purpose, e.g. the ComfyUI address), not for the normal app start; PCCOMFY_ALLOW_REAL_HOME=1 lifts it.
    The runner (tests/run_all.py) already sets its own folder, which wins."""
    if os.environ.get("PCCOMFY_HOME") or os.environ.get("PCCOMFY_ALLOW_REAL_HOME") or not is_test_script():
        return
    os.environ["PCCOMFY_HOME"] = tempfile.mkdtemp(prefix="pccomfy-test-home-")
