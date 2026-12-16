"""Manage only a verified ComfyUI listener descended from the chosen start file."""
from __future__ import annotations

import http.client
import json
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import urlsplit

from . import comfyaddr, config

IDLE = "comfyui_free_idle"
STOP = "comfyui_stop_with_photocraft"
IDLE_SECONDS = 300


class IdleTimer:
    def __init__(self):
        self.was_busy = False
        self.last_job = None
        self.deadline = None

    def update(self, now, busy, job):
        if busy:
            self.deadline = None
        elif self.was_busy or (job and job != self.last_job):
            self.deadline = now + IDLE_SECONDS
        self.was_busy = bool(busy)
        self.last_job = job
        return self.deadline is not None and now >= self.deadline


def launch(proc, url):
    """The helper must outlive the panel when PhotoCraft is still open."""
    idle = config.get_setting(IDLE) is True
    stop = config.get_setting(STOP) is True
    if not (idle or stop) or not url or not comfyaddr.is_local(url):
        return
    import psutil
    try:
        root = psutil.Process(proc.pid)
    except psutil.Error as exc:
        raise RuntimeError("Launcher exited") from exc
    parts = urlsplit(url)
    if parts.scheme != "http" or comfyaddr.real_comfy_blocked(parts.hostname, parts.port or 80):
        return
    subprocess.Popen(
        [sys.executable, "-m", "pccomfy.comfylife", str(root.pid), str(root.create_time()),
         parts.hostname, str(parts.port or 80), str(int(idle)), str(int(stop))],
        cwd=Path(__file__).resolve().parent.parent,
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        start_new_session=sys.platform != "win32",
    )


def photo_owner():
    import psutil
    cfg = config.load()["photocraft"]
    token = Path(cfg["token_file"]).expanduser().resolve()
    for proc in psutil.process_iter(["name"]):
        if not (proc.info["name"] or "").lower().startswith("photocraft"):
            continue
        try:
            args = proc.cmdline()
            if (args[args.index("--control") + 1] == str(cfg["port"])
                    and Path(args[args.index("--control-token-file") + 1]).resolve() == token):
                return proc
        except (ValueError, IndexError, OSError, psutil.Error):
            continue
    return None


def listens(proc, host, port):
    import psutil
    addresses = ("::", "::1") if host == "::1" else ("0.0.0.0", "127.0.0.1")
    return proc.is_running() and any(
        c.status == psutil.CONN_LISTEN and c.laddr.port == port and c.laddr.ip in addresses
        for c in proc.net_connections("tcp")
    )


def request(host, port, path, body=None):
    conn = http.client.HTTPConnection(host, port, timeout=3)
    try:
        conn.request("GET" if body is None else "POST", path, body,
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise OSError("ComfyUI request failed")
        return json.loads(response.read()) if body is None else None
    finally:
        conn.close()


def find_server(root, host, port):
    import psutil
    until = time.monotonic() + 300
    while root.is_running() and time.monotonic() < until:
        for proc in [root, *root.children(recursive=True)]:
            try:
                if listens(proc, host, port) and "system" in request(host, port, "/system_stats"):
                    return proc
            except (psutil.Error, OSError, ValueError, http.client.HTTPException):
                continue
        time.sleep(1)
    return None


def monitor(root, host, port, idle, stop):
    owner = photo_owner() if stop else None
    if not idle and owner is None:
        return
    server = find_server(root, host, port)
    if server is None:
        return
    timer = IdleTimer()
    while server.is_running():
        if owner is not None and not owner.is_running():
            if listens(server, host, port):
                server.terminate()
            return
        if idle:
            try:
                if not listens(server, host, port):
                    return
                job = next(iter(request(host, port, "/history?max_items=1")), None)
                busy = request(host, port, "/prompt")["exec_info"]["queue_remaining"]
                if timer.update(time.monotonic(), busy, job) and listens(server, host, port):
                    request(host, port, "/free", b'{"unload_models":true,"free_memory":true}')
                    timer.deadline = None
            except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
                # Never count time without a reliable queue reading as idle.
                timer = IdleTimer()
        time.sleep(2)


def main():
    import psutil
    pid, created, host, port, idle, stop = sys.argv[1:]
    if host not in comfyaddr.LOCAL_HOSTS:
        return
    try:
        root = psutil.Process(int(pid))
        if root.create_time() == float(created):
            monitor(root, "127.0.0.1" if host == "localhost" else host, int(port), idle == "1", stop == "1")
    except psutil.Error:
        return


if __name__ == "__main__":
    main()
