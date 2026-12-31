"""Fork only: "Update now" for a clone of a fork whose exact URL is approved in this local clone (pxc.updateFork).

Kept out of update.py, which upstream edits often: there it needs only one hunk above ``install_kind``, so upstream can
rewrite the body of that function without a merge conflict."""

from __future__ import annotations

import functools
import re
import shutil
import subprocess

PIN = "pxc.updateFork"
FORK_URL = r"https://github\.com/[a-zA-Z0-9-]+/pxc(?:\.git)?"


def allow_pinned_fork(install_kind):
    """Adds "git" for a pinned fork on main. Every other answer of upstream's ``install_kind`` stays as it is."""

    @functools.wraps(install_kind)
    def wrapper(root=None, *args, **kwargs):
        from . import config, update

        root = update.ROOT if root is None else root
        kind = install_kind(root, *args, **kwargs)
        if kind == "git" or config.is_portable(root):
            return kind
        return "git" if _pinned(update._git, root) else kind

    return wrapper


def _pinned(git, root) -> bool:
    if not (root / ".git").exists() or not shutil.which("git"):
        return False

    def ask(*args):
        r = git(root, *args, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else ""

    try:
        if ask("rev-parse", "--abbrev-ref", "HEAD") != "main":
            return False
        remote = ask("config", "--get", "branch.main.remote")
        url = ask("remote", "get-url", remote) if remote else ""
        # Only trust the exact fork URL explicitly approved in this local clone.
        return bool(re.fullmatch(FORK_URL, url)) and ask("config", "--local", "--get", PIN) == url
    except (OSError, subprocess.SubprocessError):
        return False
