"""Right-click "Reset to default" on a page setting of the main window and the Advanced settings (user 21.12.).

The default is the factory value of the current model and function (`_page_standard`, cached per page), never "Load
defaults"' side effects: the field shows the factory value, gets no blue "Changed" dot, and the value is also written
into the saved My settings of the page (only if there are some), so it stays after a restart. Fields that already have
the Cut / Copy / Paste menu get the entry at its bottom (`textkeys.field_menu` reads `reset_entry`); the other
controls get a small menu of their own. Only what "Save settings" stores: no Prompt / Negative, Seed, Live preview, x n
variants, layout opacity, Pick, Batch, custom LoRA rows or settings windows."""

from __future__ import annotations

import logging
import tkinter as tk

from . import config as cfgmod, hostos, models, smartres
from .popmenu import PopMenu

log = logging.getLogger(__name__)

LABEL = "Reset to default"
# _collect key -> key of _adv_values (the blue dots compare those)
ADV_KEYS = {
    "steps": "steps",
    "cfg": "cfg",
    "sampler": "sampler",
    "scheduler": "scheduler",
    "turbo": "turbo",
    "lora_strength": "lora_str",
    "detail": "detail",
    "creativity": "creativity",
    "context": "context",
    "feather_pct": "feather",
    "layer_mask": "lmask",
    "native": "native",
    "native_mp": "native_mp",
    "res_level": "res_level",
    "res_auto": "res_auto",
    "stage_on": "stage0",
    "stage2_on": "stage1",
    "stage3_on": "stage2",
}
FIELD_CLASSES = ("Entry", "TEntry", "Text", "Spinbox", "TSpinbox", "TCombobox")


def _same(a, b) -> bool:
    if isinstance(a, float) or isinstance(b, float):
        try:
            return abs(float(a) - float(b)) < 1e-6
        except (TypeError, ValueError):
            return False
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _adv_key(key) -> str | None:
    if isinstance(key, tuple):
        return f"sstr{key[1]}"
    return ADV_KEYS.get(key)


# a mixin: its methods and attributes are the window's own
class ResetMixin:  # pylint: disable=too-few-public-methods
    """Right-click "Reset to default"."""

    # ---------- what is registered ----------

    def _reset_specs(self) -> list:
        """(keys, name, widgets): _collect keys (("stage_strengths", i) for one strength), a name, controls."""

        def g(name):
            return getattr(self, name, None)

        def row_label(w):  # the caption in column 0 of the row of a slider
            try:
                return w.master.grid_slaves(row=int(w.grid_info().get("row", 0)), column=0)[:1]
            except (AttributeError, tk.TclError, TypeError, ValueError):
                return []

        a = getattr(self, "_adv_anchor", {})
        w_adv, l_adv = getattr(self, "w_adv", {}), getattr(self, "l_adv", {})
        specs = [
            (("start_denoise",), "Denoise", [g("w_i2i"), g("lbl_i2i_val"), g("lbl_i2i")]),
            (("vary",), "Variation intensity", list(getattr(self, "rb_vary", {}).values()) + [g("lbl_vary")]),
            (("own_layer",), "Keep object on its own layer", [g("cb_own_layer")]),
            (("scale",), "Upscale factor", list(getattr(self, "rb_scale", {}).values()) + [g("lbl_fac")]),
            (
                ("creativity",),
                "Creativity",
                [g("w_creativity"), g("lbl_creativity")] + row_label(g("w_creativity")),
            ),
            (("gen_mp",), "Size", [g("cb_gen"), g("lbl_gen")]),
            (("downsize",), "Downsize to canvas", [g("cb_downsize")]),
            (
                ("res_level", "res_auto"),
                "Resolution",
                [g("w_smart"), g("lbl_smart_dot"), g("lbl_smart_word"), g("lbl_smart_auto")] + row_label(g("w_smart")),
            ),
            (("enhance",), "Enhance my prompt", [g("cb_enhance")]),
            (("reroll_every",), "Reroll every run", [g("cb_reroll_every")]),
            (("turbo",), "LoRA", [g("cb_turbo")]),
            (("lora_strength",), "LoRA strength", [g("w_lora_str"), g("lbl_lora_str")]),
            (
                ("detail",),
                "Mix Source/New",
                [g("w_detail"), g("lbl_detail"), a.get("detail"), g("w_mix"), g("lbl_mix"), g("lbl_mix_name")],
            ),
            (
                ("context",),
                "Context",
                [w_adv.get("Context"), g("lbl_context"), a.get("context"), g("w_context_go"), g("lbl_context_go")]
                + row_label(g("w_context_go")),
            ),
            (("feather_pct",), "Edge feather", [g("w_feather"), g("lbl_feather"), a.get("feather")]),
            (("layer_mask",), "Layer mask", [g("cb_lm"), a.get("lmask")]),
            (("native",), "Original size", [g("cb_native")]),
            (("native_mp",), "Use canvas size up to", [g("w_native_mp"), g("lbl_canvas")]),
            (("steps",), "Steps", [g("w_steps"), a.get("steps")]),
            (("cfg",), "CFG", [g("w_cfg"), a.get("cfg")]),
            (("sampler",), "Sampler", [g("cb_sampler"), a.get("sampler")]),
            (("scheduler",), "Scheduler", [g("cb_sched"), a.get("scheduler")]),
            (("clip_skip",), "Clip skip", [g("w_clip_skip"), a.get("clip_skip")]),
            (("prediction",), "Prediction", [g("cb_prediction"), a.get("prediction")]),
            (("hires",), "Hires fix", [g("cb_hires")]),
            (("hires_factor",), "Hires factor", [g("cb_hires_factor")]),
            (("hires_method",), "Hires method", [g("cb_hires_method")]),
            (("hires_denoise",), "Hires denoise", [g("w_hires_denoise"), a.get("hires_denoise")]),
        ]
        for lbl, key in (("Base res.", "base_res"), ("Mask grow", "mask_grow"), ("Mask blur", "mask_blur")):
            specs.append(((key,), lbl, [w_adv.get(lbl), l_adv.get(lbl)]))
        keys = ("stage_on", "stage2_on", "stage3_on")
        for i, key in enumerate(keys):
            cbs = [getattr(self, n, [None] * 3)[i] for n in ("stage_cbs", "stage_adv_cbs", "stage_row_cbs")]
            specs.append(((key,), lambda cb=cbs[0]: _text_of(cb, "Stage"), cbs))
            scales = getattr(self, "stage_scales", [])
            if i < len(scales):
                specs.append(
                    (
                        (("stage_strengths", i),),
                        lambda cb=cbs[0]: f"{_text_of(cb, 'Stage')} strength",
                        [scales[i][1], scales[i][2]],
                    )
                )
        return specs

    def _reset_bind_all(self) -> None:
        """Hangs the menu on every registered control (again after later rows are built; a bound one is skipped)."""
        for keys, name, widgets in self._reset_specs():
            for w in widgets:
                if w is not None:
                    self._reset_bind(w, keys, name)
        t = getattr(self, "t_prompt", None)
        if t is not None:  # the field menu of the prompt gets the entry too (Negative does not)
            t.reset_entry = lambda: (self._prompt_reset_enabled(), self.reset_prompt)

    # ---------- the prompt ----------

    def _prompt_default(self) -> str:
        """The text the function starts with: in Scribble the text of the chosen chip, else the stock text."""
        mode, m = self.v_mode.get(), self._model()
        v = getattr(self, "v_sketch", None)
        if mode == "scribble" and v is not None and v.get() and hasattr(self, "_scribble_texts"):
            got = self._scribble_texts().get(v.get())
            if got is not None:
                return got
        return self._stock_prompt(mode, m.modes.get(mode) if m is not None else None)

    def _prompt_reset_enabled(self) -> bool:
        t = self.t_prompt
        if str(t.cget("state")) == "disabled":
            return False
        return t.get("1.0", "end").strip() != self._prompt_default().strip()

    def reset_prompt(self) -> None:
        """Puts the start text of the function into the prompt field (one undo step)."""
        mode, v = self.v_mode.get(), getattr(self, "v_sketch", None)
        if mode == "scribble" and v is not None and v.get() in getattr(self, "_scribble_texts", dict)():
            self._sketch_pick(v.get())  # the chip's text, its slot and tip, as a click on the chip
        else:
            self._written_for = ""  # a stock text: the upsampler runs again
            self._replace_prompt(self._prompt_default())
        self._status("Reset Prompt to default.")

    def _reset_bind(self, w, keys, name) -> None:
        if w.__dict__.get("reset_bound"):
            return
        try:
            w.reset_bound = True
            kind = w.winfo_class()
        except (AttributeError, tk.TclError):
            kind = ""
        if kind in FIELD_CLASSES:  # the one right-click menu of fields (textkeys.field_menu) shows the entry
            w.reset_entry = lambda: (self._reset_enabled(keys, w), lambda: self.reset_one(keys, name))
        if kind in FIELD_CLASSES and kind != "TCombobox":
            return
        try:
            hostos.bind_right_click(w, lambda e, w=w: self._reset_popup(e, w, keys, name, kind), add="+")
        except (AttributeError, tk.TclError) as e:
            log.debug("no reset menu on %r: %s", w, e)

    def _reset_popup(self, event, w, keys, name, kind):
        if kind == "TCombobox" and str(w.cget("state")) != "readonly":
            return None  # an editable list: the field menu (with the entry) opens
        menu = PopMenu(self.root, scale=getattr(self, "ui", 1.0))
        menu.add_command(
            label=LABEL,
            command=lambda: self.reset_one(keys, name),
            state="normal" if self._reset_enabled(keys, w) else "disabled",
        )
        menu.tk_popup(event.x_root, event.y_root)
        return "break"

    # ---------- the default ----------

    def _reset_std(self) -> dict:
        """The factory settings of this page; computed once per model, function, workflow and checkpoint."""
        key = (
            self.v_model.get(),
            self.v_mode.get(),
            self.v_workflow.get(),
            self._sdxl_chosen() if hasattr(self, "_sdxl_chosen") else "",
        )
        got = getattr(self, "_reset_cache", None)
        if got is None or got[0] != key:
            got = self._reset_cache = (key, self._page_standard())
        return got[1]

    def _reset_forget(self) -> None:
        """Drop the cached factory settings (the next right-click computes them again)."""
        self._reset_cache = None

    def _reset_keys(self, keys) -> tuple:
        """The tick of the prompt writer has a variable of its own in Fill "Edit what's there" (_sync_enhance_fixed)."""
        return ("enhance_fill",) if keys == ("enhance",) and self._fill_edit_writer() else keys

    def _reset_enabled(self, keys, w=None) -> bool:
        """False (a grey entry) when the control is disabled or every key already has its factory value."""
        try:
            if w is not None and str(w.cget("state")) == "disabled":
                return False
        except (AttributeError, tk.TclError):
            pass
        try:
            keys = self._reset_keys(keys)
            std, cur = self._reset_std(), self._collect()
            return any(not _same(_pick(cur, k), _pick(std, k)) for k in keys)
        except (tk.TclError, ValueError, TypeError, KeyError, IndexError) as e:
            log.debug("reset: no standard for %s: %s", keys, e)
            return False

    # ---------- the reset ----------

    def reset_one(self, keys, name) -> None:
        """Puts the keys of one setting on their factory values, with no blue dot, and keeps them for the next start."""
        keys = self._reset_keys(keys)
        try:
            std, cur = self._reset_std(), self._collect()
            part: dict = {"edit_tabs": models.EDIT_TABS_VERSION}
            for k in keys:
                if isinstance(k, tuple):
                    lst = list(part.get(k[0], cur[k[0]]))
                    lst[k[1]] = std[k[0]][k[1]]
                    part[k[0]] = lst
                else:
                    part[k] = std[k]
        except (tk.TclError, ValueError, TypeError, KeyError, IndexError) as e:
            self._status(f"Could not reset {_name_of(name)}: {e}", error=True)
            return
        self._apply_settings(part)
        self._reset_saved(keys, std)
        self._reset_dots(keys)
        self._status(f"Reset {_name_of(name)} to default.")

    def _reset_saved(self, keys, std: dict) -> None:
        """The saved My settings of the page lose the keys (a missing key is the factory value)."""
        model, mode = self.v_model.get(), self.v_mode.get()
        saved = dict(self._saved_page(model, mode))
        if not saved:
            return
        before = dict(saved)
        for k in keys:
            if isinstance(k, tuple):
                lst = saved.get(k[0])
                if isinstance(lst, list) and len(lst) > k[1]:
                    lst = list(lst)
                    lst[k[1]] = std[k[0]][k[1]]
                    saved[k[0]] = lst
                    if _same(lst, std[k[0]]):
                        del saved[k[0]]
            else:
                saved.pop(k, None)
        if "res_level" in keys:
            smartres.forget_native(saved)
        if saved != before:
            self._reset_write_saved(model, mode, saved)

    def _reset_write_saved(self, model: str, mode: str, saved: dict) -> None:
        cfgmod.set_saved_page(model, mode, saved or None)

    def _reset_dots(self, keys) -> None:
        """The startup value the blue dots compare with becomes the factory value for these keys: no dot."""
        base = getattr(self, "_adv_base", None)
        if base is None:
            return
        now = self._adv_values()
        for k in keys:
            adv = _adv_key(k)
            if adv in now:
                base[adv] = now[adv]
        self._adv_dots(later=True)


def _pick(d: dict, k):
    return d[k[0]][k[1]] if isinstance(k, tuple) else d[k]


def _text_of(cb, default: str) -> str:
    try:
        return str(cb.cget("text")) or default
    except (AttributeError, tk.TclError):
        return default


def _name_of(name) -> str:
    return name() if callable(name) else name
