"""Smart resolution in the window, labelled "Resolution" (docs/plan/qualitaet-hinweis.md), Ideogram 4.6 only: one row
under Generate with, while Auto is off (from the start), a button "Auto" that switches it on, a
stepless slider from Fast (left) to four times its area (right), and at the right edge a coloured dot with a word
that says how sharp the selection comes back. Fill with an empty field has no row (_smart_fixed).
From the start the slider stands at its left end, the sizes of 1.3.10.

The numbers come from pccomfy/smartres.py, the same calculation the run uses (Bridge._plan). The selection is the last
one read from PhotoCraft (`_smart_sel`: bounds and picture size, set by the watcher); without one the word is hidden
and the tooltip says to select an area."""

import os
import threading
import tkinter as tk
from tkinter import ttk

from . import config as cfgmod, imaging, jobqueue, smartres, workflows
from .inventory import BUNDLED_WORKFLOWS_DIR
from .bridge import FILL_K_BASE, FILL_K_MP, FILL_K_MP_TOP, fill_k_region
from .photocraft import PhotoCraftError
from .gui_common import (
    BUILTIN,
    NATIVE_SEL_MODES,
    SLIDER_W,
    SMART_AUTO_TIP,
    SMART_AUTO_TIP_TOP,
    SMART_AUTO_TIP_WHOLE,
    SMART_BLURRY_TIP,
    SMART_BLURRY_TIP_EDIT,
    SMART_BLURRY_TIP_EDIT_TOP,
    SMART_BLURRY_TIP_TOP,
    SMART_GRADE_COLOUR,
    SMART_GRADE_TEXT,
    SMART_LABEL,
    SMART_OOM,
    SMART_STATUS_SOFT,
    SMART_STATUS_SOFT_EDIT_TOP,
    SMART_STATUS_SOFT_TOP,
    SMART_TIP,
    SMART_TIP_WHOLE,
    Slider,
    Tooltip,
    smart_dot_tip,
)

SCALE_STEP = 0.05  # the slider's value is rounded to this (a scale of Fast's area)
SMART_WATCH_MS = 500  # how often the selection is read (probe 19.12.: document.inspect takes about 2 ms)
SMART_WATCH_BACKOFF_MS = 5000  # ... after PhotoCraft did not answer
SMART_TOP_KEY = "smart_res_top"  # settings.json: model -> the highest scale Auto may pick after an out-of-memory


# a mixin: its methods and attributes are the window's own
class SmartResMixin:  # pylint: disable=too-few-public-methods,too-many-instance-attributes
    """The Smart resolution row of the main window."""

    def _build_smart_row(self, parent):
        """One row like Context: label, (while Auto is off) "Auto", slider, then the dot and the word."""
        f = self.f_smart = ttk.Frame(parent)
        self._slider_row(f)
        lb = ttk.Label(f, text=SMART_LABEL, style="Muted.TLabel")
        lb.grid(row=0, column=0, sticky="w")
        sc = self.w_smart = Slider(
            f,
            scale=self.ui,
            from_=smartres.SCALE_MIN,
            to=smartres.SCALE_MAX,
            variable=self.v_res_level,
            command=self._on_smart_slider,
            length=self._px(SLIDER_W),
        )
        sc.grid(row=0, column=2, sticky="e", padx=8)
        tail = self.f_smart_tail = ttk.Frame(f)
        tail.grid(row=0, column=3, sticky="w")
        self.lbl_smart_dot = tk.Label(tail, text="●", bg=self._smart_bg(), bd=0, padx=0)
        self.lbl_smart_dot.pack(side="left", padx=(0, 4))
        self.lbl_smart_word = ttk.Label(tail, style="Muted.TLabel")
        self.lbl_smart_word.pack(side="left")
        self.lbl_smart_auto = ttk.Button(
            f,
            text="Auto",
            style="Small.TButton",
            width=4,  # the theme's own minimum is far wider and would push the slider over the label
            command=lambda: self.v_res_auto.set(True),
            takefocus=False,
        )
        self.tt_smart_tip = [Tooltip(w, SMART_TIP) for w in (lb, sc)]
        self.tt_smart_auto = Tooltip(self.lbl_smart_auto, SMART_AUTO_TIP)
        self.tt_smart_dot = [Tooltip(w, "") for w in (self.lbl_smart_dot, self.lbl_smart_word)]
        self._smart_sel = None  # (selectionBounds or None, (width, height)) of the picture in PhotoCraft
        self.v_res_level.trace_add("write", lambda *a: self._smart_refresh(pick=False))
        self.v_res_auto.trace_add("write", lambda *a: self._smart_auto_changed())
        self.v_context.trace_add("write", lambda *a: self._smart_refresh(pick=True))
        way = getattr(self, "v_fill_way", None)
        if way is not None:  # Fill "Add something new" has its own size rule (way K)
            way.trace_add("write", lambda *a: self._smart_refresh(pick=True))
        self._smart_auto_changed()
        self.root.after_idle(self._smart_align)
        f.bind("<Configure>", lambda e: self._smart_align(), add="+")
        self._smart_reading = False
        if not os.environ.get("PCCOMFY_NO_WATCH"):
            self.root.after(SMART_WATCH_MS, self._smart_watch)

    def _smart_align(self):
        """Dot and word and Context's value box get the same column width, so both sliders end at the same place, and
        "Auto" and the word coming and going move nothing. Where the fonts are wide (Linux) the slider gets shorter
        instead of lying on the label. Without the Resolution row Context ends where every
        other slider ends; with an empty field (row hidden) it keeps its place, or it would jump while you type."""
        try:
            wide = self.lbl_smart_dot.winfo_reqwidth() + 4 + self._smart_word_width()
            ctx_box = getattr(self, "lbl_context_go", None)
            if ctx_box is not None:
                wide = max(wide, ctx_box.winfo_reqwidth())
            auto = self.lbl_smart_auto.winfo_reqwidth()
            self.f_smart.columnconfigure(1, minsize=auto)
            self.f_smart.columnconfigure(3, minsize=wide)
            self.f_smart.rowconfigure(0, minsize=self.lbl_smart_auto.winfo_reqheight())  # the button is the tallest
            ctx = getattr(self, "f_ctx_go", None)
            if ctx is not None:
                ctx.columnconfigure(2, minsize=wide if self._smart_wanted() else 0)
            row = self.f_smart.winfo_width()
            if row > 1:  # laid out
                label = self.f_smart.grid_slaves(row=0, column=0)[0].winfo_reqwidth()
                room = row - label - self._px(4) - auto - 2 * 8 - wide
                length = max(self._px(SLIDER_W) // 2, min(self._px(SLIDER_W), room))
                if length != int(self.w_smart.cget("width")):
                    self.w_smart.configure(width=length)
        except (tk.TclError, AttributeError, ValueError, TypeError):
            pass  # the stubbed Tk of the tests

    def _smart_word_width(self) -> int:
        """The width of the longest word beside the dot, measured once."""
        if not getattr(self, "_smart_word_px", 0):
            probe = ttk.Label(self.f_smart, style="Muted.TLabel")
            widths = []
            for text in SMART_GRADE_TEXT.values():
                probe.configure(text=text)
                widths.append(probe.winfo_reqwidth())
            probe.destroy()
            self._smart_word_px = max(widths)
        return self._smart_word_px

    def _smart_auto_changed(self):
        """Auto on: the small "Auto" goes and the slider follows the selection; off: "Auto" is shown."""
        auto = bool(self.v_res_auto.get())
        try:
            if auto:
                self.lbl_smart_auto.grid_remove()
            elif not self.lbl_smart_auto.winfo_manager():
                self.lbl_smart_auto.grid(row=0, column=1, sticky="e")
        except (tk.TclError, AttributeError):
            pass
        self._smart_refresh(pick=auto)

    def _smart_busy(self) -> bool:
        """A run, a batch or a reading in flight: PhotoCraft is left alone."""
        worker = getattr(self, "worker", None)
        busy_batch = getattr(self, "_batch_busy", None)
        return bool(
            getattr(self, "_running", False)
            or (worker is not None and worker.is_alive())
            or (busy_batch is not None and busy_batch())
            or self._smart_reading
        )

    def _smart_watch(self):
        """Every SMART_WATCH_MS while the slider is shown and nothing runs: document.inspect in a thread, the answer
        through the event queue (_smart_seen). Reads only; nothing lands in PhotoCraft's history."""
        delay = SMART_WATCH_MS
        try:
            if self._smart_wanted() and not self._smart_busy():
                self._smart_reading = True
                threading.Thread(target=self._smart_read, daemon=True).start()
            delay = getattr(self, "_smart_delay", SMART_WATCH_MS)
        finally:
            try:
                self.root.after(delay, self._smart_watch)
            except tk.TclError:
                pass  # the window is gone

    def _smart_read(self):
        """The thread: one document.inspect; a PhotoCraft that does not answer slows the next try down."""
        try:
            got = smartres.selection_of(self.pc.document())
            self._smart_delay = SMART_WATCH_MS
            self.events.put(("smart-sel", got))
        except (PhotoCraftError, OSError, ValueError):  # no PhotoCraft, no picture, a modal window: try again later
            self._smart_delay = SMART_WATCH_BACKOFF_MS
        finally:
            self._smart_reading = False

    def _smart_seen(self, got):
        """An answer of the watcher: a new selection (or picture size) sets the slider again when Auto is on; the same
        one changes nothing."""
        if got == getattr(self, "_smart_sel", None):
            return
        self._smart_sel = got
        self._smart_refresh(pick=True)

    def _smart_bg(self) -> str:
        try:
            return ttk.Style().lookup("TFrame", "background") or "#535353"
        except tk.TclError:
            return "#535353"

    def _on_smart_slider(self, *_a):
        """A drag or click: the value in steps of SCALE_STEP; touching the slider switches Auto off."""
        try:
            v = float(self.v_res_level.get())
        except (tk.TclError, ValueError):
            return
        v = smartres.as_scale(round(v / SCALE_STEP) * SCALE_STEP)
        if bool(self.v_res_auto.get()):
            self.v_res_auto.set(False)
        if float(self.v_res_level.get()) != v:
            self.v_res_level.set(v)

    def _place_smart(self):
        """The row under Generate (below Context when that stands there too), only for Ideogram 4.6 in Fill, Remove and
        the Edit tabs."""
        row = getattr(self, "f_smart", None)
        if row is None:
            return
        self._smart_was_fixed = self._smart_fixed()
        self._smart_align()
        want = self._smart_wanted() and not self._smart_was_fixed
        try:
            shown = bool(row.winfo_manager())
            if want and not shown:
                ctx = getattr(self, "f_ctx_go", None)
                after = ctx if ctx is not None and ctx.winfo_manager() else self.f_go
                row.pack(fill="x", padx=10, pady=(4, 0), after=after)
            elif not want and shown:
                row.pack_forget()
            if want != shown and getattr(self, "_sized", False):
                self.root.after_idle(self._fit_height)
        except (tk.TclError, AttributeError):
            pass  # the stubbed Tk of the tests
        if want:
            self._smart_refresh(pick=True)

    def _smart_fixed(self) -> bool:
        """Fill with an empty field blends in at the model's usual size only: with more pixels it more often paints one
        texture over the whole selection. No slider then, and no "original size" row in its place."""
        if self.v_mode.get() != "inpaint" or not self._smart_wanted() or self.fill_way_edit():
            return False
        spec = self._model().modes.get("inpaint")
        return bool(spec is not None and spec.fill_empty and not self._prompt_text())

    def _smart_prompt_seen(self):
        """The prompt field may have become empty or got a text: the row goes or comes."""
        if self._smart_fixed() != getattr(self, "_smart_was_fixed", False):
            self._place_smart()

    def _smart_spec(self) -> smartres.Spec:
        try:
            base = int(self.v_res.get())
        except (tk.TclError, ValueError):
            base = 1024
        return smartres.Spec(base, self._run_mode() == "edit", self._res_cap() or None, self._smart_multiple())

    def _smart_multiple(self) -> int:
        """The graph's size step (Ideogram: 32), so the window rounds as Bridge._plan does; 16 when it cannot tell."""
        try:
            wf = self.v_workflow.get()
            if wf and wf != BUILTIN and (self.workflows_dir / wf).is_file():
                path = self.workflows_dir / wf
            else:
                spec = self._model().modes[self._run_mode()]
                path = BUNDLED_WORKFLOWS_DIR / spec.workflow
            cache = self.__dict__.setdefault("_smart_mult_cache", {})
            if path not in cache:
                cache[path] = workflows.size_multiple(workflows.load_template(str(path)))
            return cache[path]
        except (AttributeError, KeyError, OSError, ValueError, TypeError):
            return 16

    def _smart_crop(self) -> "tuple[tuple[int, int], tuple[int, int] | None] | None":
        """(crop size, selection size) of the last selection read from PhotoCraft, as the run would build it."""
        got = getattr(self, "_smart_sel", None)
        if not got:
            return None
        bounds, canvas = got
        sel_mode = self.v_mode.get() in NATIVE_SEL_MODES
        if sel_mode and not bounds:
            return None  # Fill and Remove need a selection
        if not sel_mode:
            bounds = None  # Edit, Multi, Sketch and Scribble send the whole picture; a selection is ignored
        try:
            ctx = float(self.v_context.get())
        except (tk.TclError, ValueError):
            ctx = 0.4
        if sel_mode and self._smart_way_k():
            x, y, w, h = (int(round(v)) for v in bounds)
            x, y = max(0, x), max(0, y)
            box = imaging.Box(x, y, max(1, min(w, canvas[0] - x)), max(1, min(h, canvas[1] - y)))
            region = fill_k_region(box, canvas, ctx)
            crop = (region.w, region.h)
        else:
            crop = smartres.crop(bounds, canvas, ctx, sel_mode)
        sel = smartres.crop(bounds, canvas, 0.0, False) if bounds else None
        return crop, sel

    def _smart_way_k(self) -> bool:
        """Fill "Add something new" with Ideogram (way K): own crop, 3.1 MP up to its own size."""
        way_k = getattr(self, "fill_way_k", None)
        return bool(self.v_mode.get() == "inpaint" and way_k is not None and way_k() and not self._smart_fixed())

    def _smart_size(self, crop: tuple[int, int], level: float) -> tuple[int, int]:
        """The size the run sends for this crop at scale `level` (MiniMax Edit: its chosen area times it; way K: the
        crop's own size from 1024² up to its cap, as Bridge._plan sends it)."""
        if self._smart_way_k():
            cap = smartres.k_cap(level, FILL_K_MP, FILL_K_MP_TOP)
            base = imaging.native_base(crop[0], crop[1], FILL_K_BASE, cap)
            return imaging.gen_size(crop[0], crop[1], base, multiple=self._smart_multiple())
        if self._run_mode() == "edit" and self._gen_wanted():
            try:
                chosen = float(self.v_gen_mp.get())
            except (tk.TclError, ValueError):
                chosen = 4.0
            mp = smartres.gen_mp(chosen, level, crop, self._res_cap() or None)
            return imaging.area_size(crop[0], crop[1], mp, multiple=32)
        return smartres.size(crop[0], crop[1], self._smart_spec(), level)

    def _res_top(self) -> float:
        """The highest scale Auto picks for this model on this GPU: the right end, or half the scale that ran out of
        graphics memory (until a larger one runs, or Load defaults)."""
        tops = cfgmod.get_setting(SMART_TOP_KEY, {}) or {}
        got = tops.get(self.v_model.get()) if isinstance(tops, dict) else None
        return smartres.as_scale(got) if got else smartres.SCALE_MAX

    def _smart_set_top(self, model: str, top: "float | None"):
        tops = cfgmod.get_setting(SMART_TOP_KEY, {}) or {}
        tops = dict(tops) if isinstance(tops, dict) else {}
        if top is None or top >= smartres.SCALE_MAX:
            tops.pop(model, None)
        else:
            tops[model] = smartres.as_scale(top)
        cfgmod.set_setting(SMART_TOP_KEY, tops or None)

    def _smart_forget_top(self):
        """Load defaults: the remembered limit of this model goes."""
        self._smart_set_top(self.v_model.get(), None)

    def _smart_run_started(self, req) -> str:
        """At the send: remember model and scale for the end, and the status note when the selection comes back soft."""
        self._smart_run = (self.v_model.get(), float(getattr(req, "res_level", 0) or 0))
        return self._smart_status()

    def _smart_run_ended(self, ok: bool, message: str) -> str:
        """At the end: an out-of-memory above Fast halves the scale Auto may use for this model and gives its own
        message; a run that went through above the limit lifts it again. Returns the message to show instead of the
        error, or ""."""
        model, level = getattr(self, "_smart_run", ("", 0.0))
        self._smart_run = ("", 0.0)
        if not level:
            return ""
        lv = smartres.as_scale(level)
        if not ok and lv > smartres.SCALE_MIN and jobqueue.is_oom(message):
            self._smart_set_top(model, max(smartres.SCALE_MIN, lv / 2))
            return SMART_OOM
        if ok and model:
            tops = cfgmod.get_setting(SMART_TOP_KEY, {}) or {}
            top = tops.get(model) if isinstance(tops, dict) else None
            if top and lv > smartres.as_scale(top):
                self._smart_set_top(model, lv)
        return ""

    def _smart_refresh(self, pick: bool = False):
        """Word, dot and tooltips for the slider's value; with `pick` and Auto on the slider first goes to the smallest
        sharp scale."""
        if not hasattr(self, "lbl_smart_word") or not self._smart_wanted():
            return
        level = smartres.as_scale(self.v_res_level.get())
        got = self._smart_crop()
        top = self._res_top()
        if got and pick and bool(self.v_res_auto.get()):
            crop0 = got[0]
            if self._smart_way_k():
                best = smartres.search_scale(lambda s: self._smart_size(crop0, s), crop0, self.v_model.get(), top)
            else:
                best = smartres.pick_scale(crop0[0], crop0[1], self._smart_spec(), self.v_model.get(), top)
            if abs(best - level) > 1e-6:
                self.v_res_level.set(best)  # the trace comes back here with the new value
                return
        try:
            limited = SMART_AUTO_TIP_TOP if top < smartres.SCALE_MAX else ""
            whole = self.v_mode.get() not in NATIVE_SEL_MODES
            for tt in self.tt_smart_tip:
                tt.text = (SMART_TIP_WHOLE if whole else SMART_TIP) + limited
            self.tt_smart_auto.text = (SMART_AUTO_TIP_WHOLE if whole else SMART_AUTO_TIP) + limited
            if not got:
                self.lbl_smart_word.configure(text="")
                self.lbl_smart_dot.configure(fg=self._smart_bg())
                for tt in self.tt_smart_dot:
                    tt.text = smart_dot_tip(None, 0, 0)
                return
            crop, sel = got
            k = smartres.k_of(self._smart_size(crop, level), crop)
            grade = smartres.grade(k, self.v_model.get())
            self.lbl_smart_word.configure(text=SMART_GRADE_TEXT[str(grade)])
            self.lbl_smart_dot.configure(fg=SMART_GRADE_COLOUR[str(grade)])
            k_top = smartres.k_of(self._smart_size(crop, smartres.SCALE_MAX), crop)
            for tt in self.tt_smart_dot:
                tt.text = smart_dot_tip(sel or crop, k, k_top, whole=sel is None) + self._smart_advice(
                    grade, level, whole=sel is None
                )
        except (tk.TclError, AttributeError):
            pass

    def _smart_advice(self, grade: smartres.Grade, level: float, whole: bool = False) -> str:
        """What to do when the selection comes back blurry: the slider to the right, or at its top a smaller selection
        (Edit, which sends the whole picture: a smaller picture)."""
        if grade is not smartres.Grade.SOFT:
            return ""
        at_top = level >= self._res_top() - 1e-6
        if whole:
            return SMART_BLURRY_TIP_EDIT_TOP if at_top else SMART_BLURRY_TIP_EDIT
        return SMART_BLURRY_TIP_TOP if at_top else SMART_BLURRY_TIP

    def _smart_status(self) -> str:
        """The tip in the status line during the run: only when the selection may come back clearly soft."""
        got = self._smart_crop() if self._smart_wanted() else None
        if not got:
            return ""
        level = self._res_level()
        crop, sel = got
        k = smartres.k_of(self._smart_size(crop, level), crop)
        if smartres.grade(k, self.v_model.get()) is not smartres.Grade.SOFT:
            return ""
        if level < self._res_top() - 1e-6 and not self._smart_fixed():
            return SMART_STATUS_SOFT
        return SMART_STATUS_SOFT_EDIT_TOP if sel is None else SMART_STATUS_SOFT_TOP
