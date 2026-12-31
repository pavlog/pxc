"""The monitor under a point of the screen (Windows API): Tk knows only the size of the first monitor."""

from __future__ import annotations

import ctypes
from ctypes import wintypes


class _MonitorInfo(ctypes.Structure):
    """MONITORINFO of the Windows API."""

    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def monitor_area(x: int, y: int, work: bool = False) -> tuple[int, int, int, int] | None:
    """(x0, y0, x1, y1) of the monitor under the point, with `work` without the taskbar; None on other systems."""
    try:
        u = ctypes.windll.user32
        u.MonitorFromPoint.argtypes = [wintypes.POINT, wintypes.DWORD]
        u.MonitorFromPoint.restype = wintypes.HANDLE
        info = _MonitorInfo(ctypes.sizeof(_MonitorInfo))
        hm = u.MonitorFromPoint(wintypes.POINT(int(x), int(y)), 2)  # 2 = the nearest monitor
        if hm and u.GetMonitorInfoW(hm, ctypes.byref(info)):
            r = info.rcWork if work else info.rcMonitor
            return r.left, r.top, r.right, r.bottom
    except (AttributeError, OSError, TypeError, ValueError, ctypes.ArgumentError):
        pass  # no Windows, or the stubbed Tk of the tests
    return None
