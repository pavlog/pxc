"""What the fork needs from the updater and the window after an upstream merge: "Update now" pulls only a clone whose URL
is upstream's or pinned (pxc.updateFork), never over files changed by hand, and the merged window opens with the fork's
switches. Upstream's own texts and layout are not checked here, so an ordinary upstream change does not stop the sync.

    python tests/test_update_check.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TMP = tempfile.mkdtemp(prefix="pccomfy-update-")
os.environ["PCCOMFY_HOME"] = TMP
os.environ["PCCOMFY_NO_UPDATE_CHECK"] = "1"       # the window never asks GitHub by itself
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pccomfy import comfylife, config, update  # noqa: E402

FORK = "https://github.com/example/pxc.git"


def git(cwd, *args):
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    assert r.returncode == 0, (args, r.stderr)
    return r.stdout.strip()


def is_git(folder):
    return update.install_kind(folder) == "git"


def check_urls():
    for url in ("https://github.com/phil-haderer/pxc", "https://github.com/phil-haderer/pxc.git",
                "git@github.com:phil-haderer/pxc.git"):
        assert update.is_public_repo_url(url), url
    for url in (FORK, "https://github.com/phil-haderer/pxc-dev.git", "https://example.com/phil-haderer/pxc", ""):
        assert not update.is_public_repo_url(url), url


def check_pin(clone):
    """Only main, only the exact pinned GitHub URL of a fork."""
    git(clone, "remote", "set-url", "origin", FORK)
    assert not is_git(clone)                                          # a fork without a pin
    git(clone, "config", "--local", "pxc.updateFork", "https://github.com/someone-else/pxc.git")
    assert not is_git(clone)                                          # the pin names another fork
    git(clone, "config", "--local", "pxc.updateFork", FORK)
    assert is_git(clone)
    git(clone, "checkout", "-q", "-b", "other")
    assert not is_git(clone)                                          # not on main
    git(clone, "checkout", "-q", "main")
    (clone / config.PORTABLE_MARKER).write_text("PxC portable")
    assert update.install_kind(clone) == "portable"                   # the portable ZIP wins over a pin
    (clone / config.PORTABLE_MARKER).unlink()
    for url in ("https://example.com/example/pxc.git", "http://github.com/example/pxc.git",
                "https://github.com/example/other.git"):              # pinned, but no fork of pxc on GitHub
        git(clone, "remote", "set-url", "origin", url)
        git(clone, "config", "--local", "pxc.updateFork", url)
        assert not is_git(clone), url


def check_pull(origin, work, clone):
    """git_update on a pinned fork. git itself sends the fork's address to the local origin (url.insteadOf)."""
    git(clone, "remote", "set-url", "origin", FORK)
    git(clone, "config", "--local", "pxc.updateFork", FORK)

    def publish(name, text):
        (work / name).write_text(text)
        git(work, "commit", "-qam", text)
        git(work, "push", "-q", "origin", "HEAD:main")

    real_git = update._git

    def local_git(root, *args, **kw):
        if args[0] == "pull":
            args = ("-c", f"url.{origin}.insteadOf={FORK}", *args)
        return real_git(root, *args, **kw)

    update._git = local_git
    try:
        ok, text = update.git_update(clone)
        assert ok, text                                               # nothing new
        publish("a.txt", "2\n")
        ok, text = update.git_update(clone)
        assert ok and (clone / "a.txt").read_text() == "2\n", text
        publish("requirements.txt", "pillow\nnumpy\n")
        ok, text = update.git_update(clone)
        assert ok and "setup" in text, text                           # new packages: says to run the setup again
        (clone / "a.txt").write_text("changed by hand\n")
        publish("requirements.txt", "pillow\n")
        before = git(clone, "rev-parse", "HEAD")
        ok, text = update.git_update(clone)                           # refused even when the pull touches another file
        assert not ok and git(clone, "rev-parse", "HEAD") == before, text
        assert (clone / "a.txt").read_text() == "changed by hand\n"
        git(clone, "checkout", "-q", "--", "a.txt")
        git(clone, "config", "--local", "--unset", "pxc.updateFork")
        assert not update.git_update(clone)[0] and (clone / "a.txt").read_text() == "2\n"    # no pin, no pull
    finally:
        update._git = real_git


def check_git():
    base = Path(tempfile.mkdtemp(prefix="pccomfy-upd-git-"))
    origin, work, clone = base / "origin.git", base / "work", base / "clone"
    try:
        git(base, "init", "-q", "--bare", "-b", "main", str(origin))
        git(base, "clone", "-q", str(origin), str(work))
        git(work, "config", "user.name", "t")
        git(work, "config", "user.email", "t@t")
        (work / "a.txt").write_text("1\n")
        (work / "requirements.txt").write_text("pillow\n")
        git(work, "add", ".")
        git(work, "commit", "-qm", "one")
        git(work, "push", "-q", "origin", "HEAD:main")
        git(base, "clone", "-q", "-b", "main", str(origin), str(clone))
        check_pin(clone)
        check_pull(origin, work, clone)
    finally:
        shutil.rmtree(base, ignore_errors=True)


def widgets(w):
    yield w
    for child in w.winfo_children():
        yield from widgets(child)


def check_window():
    try:
        import tkinter
        tkinter.Tk().destroy()
    except Exception as e:
        if os.environ.get("CI"):                                      # the sync must never skip this part
            raise
        print(f"SKIPPED window part (no Tk window: {e})")
        return
    from pccomfy import gui
    gui.winlink.available = lambda: False
    cfg = config.load()
    cfg["comfyui"]["url"] = "http://127.0.0.1:1"
    cfg["photocraft"]["port"] = 1
    app = gui.App(cfg)
    try:
        app.root.withdraw()
        app.open_settings()
        app.root.update()
        texts = {}
        for w in widgets(app.root):
            if w.winfo_class() == "TCheckbutton":
                texts[str(w.cget("text"))] = w
        assert "Check for updates" in texts, sorted(texts)
        for key, label in ((comfylife.IDLE, "Free VRAM after 5 minutes without a generation"),
                           (comfylife.STOP, "Stop ComfyUI when PhotoCraft exits")):
            assert label in texts, (label, sorted(texts))
            assert config.get_setting(key) is None                    # off from the factory
            texts[label].invoke()
            assert config.get_setting(key) is True, key
            texts[label].invoke()
            assert config.get_setting(key) is None, key
    finally:
        app.root.destroy()


def main():
    try:
        check_urls()
        check_git()
        check_window()
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("ok update check")


if __name__ == "__main__":
    main()
