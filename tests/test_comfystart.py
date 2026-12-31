"""What the fork needs from comfystart after an upstream merge: a ComfyUI started by PxC gets the session controls of
comfylife, and nothing starts by itself or for another computer. Upstream's own wording and layout are not checked here,
so an ordinary upstream change does not stop the daily sync.

    python tests/test_comfystart.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pccomfy import comfylife, comfystart as cs  # noqa: E402
from pccomfy import config as cfgmod  # noqa: E402

LOCAL, REMOTE = "http://127.0.0.1:8188", "http://192.168.0.10:8188"


class FakeProc:
    pid = 4321

    def poll(self):
        return None                                                  # still running


started, controlled = [], []


def fake_popen(cmd, **kw):
    started.append(cmd)
    return FakeProc()


def start(url, launch=lambda proc, url: controlled.append((proc, url))):
    """The path of the real app: PxC itself starts the file. Only Popen and the helper are stand-ins."""
    cs._proc = None
    with patch.object(subprocess, "Popen", fake_popen), patch.object(comfylife, "launch", launch), patch.object(
        cs, "from_tests_folder", lambda: False, create=True
    ), patch.object(cs, "is_pxc_itself", lambda: True, create=True):
        return cs.start(str(script), url=url, popen=fake_popen, windows=False, log_dir=tmp / "log")


tmp = Path(tempfile.mkdtemp())
script = tmp / "start comfy.sh"
script.write_text("#!/bin/sh\n", encoding="utf-8")

# the fork's hook: the started process and its address reach comfylife, exactly once
ok, msg = start(LOCAL)
assert ok and len(started) == 1, msg
assert str(script) in started[0], started                            # a path with a space stays one argument
assert len(controlled) == 1 and isinstance(controlled[0][0], FakeProc) and controlled[0][1] == LOCAL, controlled


# the controls fail: ComfyUI runs all the same, and the text says that they are missing
def broken(proc, url):
    raise RuntimeError("Launcher exited")


ok, msg = start(LOCAL, launch=broken)
assert ok and "without session controls" in msg and len(started) == 2, msg

# another computer: nothing is started, nothing is controlled
ok, msg = start(REMOTE)
assert not ok and len(started) == 2 and len(controlled) == 1, msg

# a second start while the first still runs is refused
start(LOCAL)
n = len(started)
assert not cs.start(str(script), url=LOCAL, popen=fake_popen, windows=False, log_dir=tmp / "log")[0] and len(started) == n

# the automatic start: off by default, on only with the tick, a file, a local address and nothing answering
store = {}
with patch.object(cfgmod, "get_setting", lambda k, d=None: store.get(k, d)):
    cs._proc = None
    assert cs.should_autostart(LOCAL, False) is False
    store[cs.KEY_AUTO] = True
    assert cs.should_autostart(LOCAL, False) is False
    store[cs.KEY_FILE] = str(script)
    assert cs.should_autostart(LOCAL, False) is True
    assert cs.should_autostart(LOCAL, True) is False and cs.should_autostart(REMOTE, False) is False
print("ALL OK (comfystart)")
