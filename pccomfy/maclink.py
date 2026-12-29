"""macOS: PxC goes with PhotoCraft (G120, G114).

Tk has no owner window there, so PxC looks a few times a second which program is in front and whether PhotoCraft has a
window on the screen, and hides or shows itself as a whole (NSApp hide), which leaves every window as it was. ``step``
decides (no macOS needed, tests/test_maclink.py); the rest asks macOS through the Objective-C runtime. No screen
recording or accessibility permission is needed: only owner, layer and process are read."""

import ctypes
import ctypes.util
import os
from typing import NamedTuple

from . import testguard
from .hostos import IS_MAC

NAME = "PhotoCraft"
FINDER = "com.apple.finder"  # the same in every language
POLL_MS = 200
HIDE_AFTER = 2  # looks in a row with another program in front: a short change of the front program hides nothing

# "allowing idle system sleep": a hidden program would else be slowed down (App Nap), and a run with it
ACTIVITY = 0x00FFFFFF & ~(1 << 20)
ON_SCREEN_ONLY, NO_DESKTOP = 1, 16
UTF8 = 0x08000100
CF_INT = 9
ABOVE = 1  # NSWindowAbove


class Seen(NamedTuple):
    """One look at macOS. `front`: "photocraft", "pxc", "finder", "other" or "" (unknown)."""

    running: bool
    visible: bool
    front: str
    hidden: bool


class State(NamedTuple):
    """What `step` keeps from one look to the next."""

    was_visible: bool = False  # PhotoCraft had a window on the screen at the last look
    known: bool = False  # it had one at least once: before that PxC is never hidden
    other: int = 0  # looks in a row with another program in front


def step(state: State, seen: Seen) -> tuple[State, bool]:
    """(new state, whether PxC should be hidden now)."""
    if not seen.running:
        return State(), False
    known = state.known or seen.visible
    other = state.other + 1 if seen.front == "other" else 0
    hide = seen.hidden
    if not known:
        hide = False
    elif state.was_visible and not seen.visible:
        hide = True  # minimised just now
    elif seen.front == "photocraft":
        hide = not seen.visible
    elif seen.front == "pxc":
        # PxC chosen in the Dock while PhotoCraft is minimised: it stays as macOS shows it
        hide = seen.hidden and not seen.visible
    elif other >= HIDE_AFTER:
        hide = True
    # the Finder hides nothing: pictures are dragged from it into PxC, which lies behind it (step_behind)
    return State(seen.visible, known, other), hide


def step_behind(behind: bool, seen: Seen) -> bool:
    """Whether PxC should lie behind the Finder now. With another program in front it stays as it is (hidden soon)."""
    if seen.front == "finder":
        return seen.running
    return behind and seen.running and seen.front not in ("photocraft", "pxc")


# one attribute per kind of call to macOS
class MacApi:  # pylint: disable=too-many-instance-attributes
    """The few calls to macOS. Raises when a library or a call is missing; `start` then leaves PxC as it was."""

    def __init__(self, name: str = NAME):
        self.name = name.lower()
        vp = ctypes.c_void_p
        self.objc = objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        objc.objc_getClass.restype = objc.sel_registerName.restype = vp
        objc.objc_getClass.argtypes = objc.sel_registerName.argtypes = [ctypes.c_char_p]
        addr = ctypes.cast(objc.objc_msgSend, vp).value
        self._obj = ctypes.CFUNCTYPE(vp, vp, vp)(addr)
        self._obj_arg = ctypes.CFUNCTYPE(vp, vp, vp, vp)(addr)
        self._at = ctypes.CFUNCTYPE(vp, vp, vp, ctypes.c_ulong)(addr)
        self._int = ctypes.CFUNCTYPE(ctypes.c_int, vp, vp)(addr)
        self._count = ctypes.CFUNCTYPE(ctypes.c_ulong, vp, vp)(addr)
        self._bool = ctypes.CFUNCTYPE(ctypes.c_bool, vp, vp)(addr)
        self._text = ctypes.CFUNCTYPE(ctypes.c_char_p, vp, vp)(addr)
        self._long = ctypes.CFUNCTYPE(ctypes.c_long, vp, vp)(addr)
        self._set_long = ctypes.CFUNCTYPE(None, vp, vp, ctypes.c_long)(addr)
        self._order = ctypes.CFUNCTYPE(None, vp, vp, ctypes.c_long, ctypes.c_long)(addr)
        self._levels: dict[int, int] = {}  # windows lying behind the Finder: number -> level before, front first
        self._activity = ctypes.CFUNCTYPE(vp, vp, vp, ctypes.c_uint64, vp)(addr)
        self.cf = cf = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreFoundation"))
        self.cg = cg = ctypes.cdll.LoadLibrary(ctypes.util.find_library("CoreGraphics"))
        cg.CGWindowListCopyWindowInfo.restype = vp
        cg.CGWindowListCopyWindowInfo.argtypes = [ctypes.c_uint32, ctypes.c_uint32]
        cf.CFArrayGetCount.restype, cf.CFArrayGetCount.argtypes = ctypes.c_long, [vp]
        cf.CFArrayGetValueAtIndex.restype, cf.CFArrayGetValueAtIndex.argtypes = vp, [vp, ctypes.c_long]
        cf.CFDictionaryGetValue.restype, cf.CFDictionaryGetValue.argtypes = vp, [vp, vp]
        cf.CFNumberGetValue.restype = ctypes.c_bool
        cf.CFNumberGetValue.argtypes = [vp, ctypes.c_long, vp]
        cf.CFStringCreateWithCString.restype = vp
        cf.CFStringCreateWithCString.argtypes = [vp, ctypes.c_char_p, ctypes.c_uint32]
        cf.CFRelease.argtypes = [vp]
        self._pid_key = vp.in_dll(cg, "kCGWindowOwnerPID")
        self._layer_key = vp.in_dll(cg, "kCGWindowLayer")
        self._number_key = vp.in_dll(cg, "kCGWindowNumber")
        self.app = self._send(self._cls("NSApplication"), "sharedApplication")
        self.workspace = self._send(self._cls("NSWorkspace"), "sharedWorkspace")

    def _cls(self, name: str):
        return self.objc.objc_getClass(name.encode())

    def _sel(self, name: str):
        return self.objc.sel_registerName(name.encode())

    def _send(self, obj, name: str):
        return self._obj(obj, self._sel(name))

    def _name_of(self, app) -> str:
        return self._string(app, "localizedName").lower()

    def _string(self, obj, name: str) -> str:
        text = self._send(obj, name)
        raw = self._text(text, self._sel("UTF8String")) if text else None
        return raw.decode("utf-8", "replace") if raw else ""

    def _front(self, app, pids: set[int]) -> str:
        """Which program `app` is, as Seen.front names it."""
        pid = self._pid_of(app) if app else 0
        if not pid:
            return ""
        if pid == os.getpid():
            return "pxc"
        if pid in pids:
            return "photocraft"
        return "finder" if self._string(app, "bundleIdentifier") == FINDER else "other"

    def _pid_of(self, app) -> int:
        return int(self._int(app, self._sel("processIdentifier")))

    def _photocraft_pids(self) -> set[int]:
        apps = self._items(self._send(self.workspace, "runningApplications"))
        return {self._pid_of(a) for a in apps if self._name_of(a) == self.name}

    def _items(self, array) -> list:
        n = int(self._count(array, self._sel("count"))) if array else 0
        return [self._at(array, self._sel("objectAtIndex:"), i) for i in range(n)]

    def _number(self, info, key) -> int | None:
        ref, out = self.cf.CFDictionaryGetValue(info, key), ctypes.c_int()
        return out.value if ref and self.cf.CFNumberGetValue(ref, CF_INT, ctypes.byref(out)) else None

    def left_over(self) -> bool:
        """True when a window of the hidden PxC is still on the screen."""
        return self._on_screen({os.getpid()}, any_layer=True)

    def _on_screen(self, pids: set[int], any_layer: bool = False) -> bool:
        return self._first_window(pids, any_layer) is not None

    def _first_window(self, pids: set[int], any_layer: bool = False) -> int | None:
        """The number of the frontmost window of these programs on the screen."""
        wins = self.cg.CGWindowListCopyWindowInfo(ON_SCREEN_ONLY | NO_DESKTOP, 0)
        if not wins:
            return None
        try:
            infos = (self.cf.CFArrayGetValueAtIndex(wins, i) for i in range(self.cf.CFArrayGetCount(wins)))
            return next(
                (
                    self._number(w, self._number_key)
                    for w in infos
                    if self._number(w, self._pid_key) in pids and (any_layer or self._number(w, self._layer_key) == 0)
                ),
                None,
            )
        finally:
            self.cf.CFRelease(wins)

    def look(self) -> Seen:
        """Asks macOS once (about 0.6 ms)."""
        pool = self._send(self._cls("NSAutoreleasePool"), "new")
        try:
            pids = self._photocraft_pids()
            front = self._front(self._send(self.workspace, "frontmostApplication"), pids)
            hidden = bool(self._bool(self.app, self._sel("isHidden")))
            return Seen(bool(pids), bool(pids) and self._on_screen(pids), front, hidden)
        finally:
            self._send(pool, "drain")

    def hide(self) -> None:
        """Hides every window of PxC. Not while it is the active program: Tk's window would stay on the screen."""
        self._send(self.app, "deactivate")
        self._obj_arg(self.app, self._sel("hide:"), None)

    def show(self) -> None:
        """Shows them again where they were."""
        self._send(self.app, "unhideWithoutActivation")  # the keys stay with PhotoCraft

    def go_behind(self) -> None:
        """PxC's windows leave the level above all programs and lie right above PhotoCraft's, so behind the Finder.
        Again at every look: a window that opened meanwhile goes too."""
        number, level = self._sel("windowNumber"), self._sel("level")
        high = [w for w in self._items(self._send(self.app, "orderedWindows")) if self._long(w, level) > 0]
        if not high:
            return
        below = self._first_window(self._photocraft_pids())
        for win in high:  # front first: each next one goes right above PhotoCraft, so under the one before
            self._levels[int(self._long(win, number))] = int(self._long(win, level))
            self._set_long(win, self._sel("setLevel:"), 0)
            if below is not None:
                self._order(win, self._sel("orderWindow:relativeTo:"), ABOVE, below)

    def come_back(self) -> None:
        """The windows get their level back, the front one last, so their order stays."""
        now = {int(self._long(w, self._sel("windowNumber"))): w for w in self._items(self._send(self.app, "windows"))}
        for number, level in reversed(self._levels.items()):
            if number in now:
                self._set_long(now[number], self._sel("setLevel:"), level)
        self._levels.clear()

    def stay_awake(self) -> None:
        """No App Nap while PxC is hidden: a run goes on at full speed."""
        reason = self.cf.CFStringCreateWithCString(None, b"PxC follows PhotoCraft", UTF8)
        info = self._send(self._cls("NSProcessInfo"), "processInfo")
        token = self._activity(info, self._sel("beginActivityWithOptions:reason:"), ACTIVITY, reason)
        self._send(token, "retain")  # for as long as PxC runs


def start(root, api=None) -> bool:
    """Follows PhotoCraft from now on. False when this is no Mac, a test, or macOS refuses."""
    if api is None:
        if not IS_MAC or testguard.is_test_script():
            return False
        try:
            api = MacApi()
            api.stay_awake()
        except (OSError, AttributeError, TypeError, ValueError):
            return False
    state, behind = State(), False

    def look():
        nonlocal state, behind
        seen = api.look()
        state, hide = step(state, seen)
        was, behind = behind, step_behind(behind, seen)
        if seen.front == "finder" and behind:
            api.go_behind()
        elif was and not behind:
            api.come_back()
        if hide != seen.hidden:
            (api.hide if hide else api.show)()
        elif hide and api.left_over():
            api.show()
            root.after(POLL_MS, api.hide)  # not at once: macOS would take both as one
        root.after(POLL_MS, look)

    root.after(POLL_MS, look)
    return True
