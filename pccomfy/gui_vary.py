"""Vary Image in the window: the row "Variation intensity" (Subtle / Strong) under the prompt, and the text PxC writes
into an empty prompt field (vary.py has the rules, Bridge._vary_prompt asks the text model)."""

import tkinter as tk
from tkinter import ttk

from . import manifest
from .gui_common import Tooltip, bold_ipadx
from .vary import Strength, VaryWay

VARY_LABEL = "Variation intensity"
VARY_BUTTONS = {  # texts chosen by the user 22.12.
    Strength.SUBTLE: ("Subtle", "Small changes: details, texture and light. The picture stays clearly the same."),
    Strength.STRONG: (
        "Strong",
        "Bigger changes in the details; layout and subject stay. Faces can turn into other people.",
    ),
}


# a mixin: its methods and attributes are the window's own
class VaryMixin:  # pylint: disable=too-few-public-methods
    """The function Vary Image."""

    def _build_vary_row(self, parent):
        self._vary_text = ("", "")  # (text, picture key) PxC wrote into the prompt field last
        self.v_vary = tk.StringVar(value=Strength.SUBTLE)
        f = self.f_vary = ttk.Frame(parent)
        self.lbl_vary = ttk.Label(f, text=VARY_LABEL)
        self.lbl_vary.grid(row=0, column=0, sticky="w")
        row = ttk.Frame(f)
        row.grid(row=0, column=1, sticky="w", padx=(12, 0))
        self.rb_vary = {}
        for i, (key, (text, tip)) in enumerate(VARY_BUTTONS.items()):
            b = ttk.Radiobutton(row, text=text, value=str(key), variable=self.v_vary, style="Small.Toolbutton")
            b.pack(side="left", padx=(0 if i == 0 else 4, 0), ipadx=bold_ipadx(text))
            Tooltip(b, tip)
            self.rb_vary[key] = b

    def _update_vary_row(self):
        """The row stands under the prompt, only in Vary Image."""
        if self.v_mode.get() == "vary":
            self.f_vary.pack(fill="x", padx=10, pady=4, after=self._below_prompt())
        else:
            self.f_vary.pack_forget()

    def _vary_denoise(self) -> float:
        """The start denoise of the chosen button for this model."""
        m = self._model()
        spec = m.modes.get("vary") if m else None
        if spec is None or not spec.vary:
            return 1.0
        subtle, strong = spec.vary
        return strong if self.v_vary.get() == Strength.STRONG else subtle

    def _vary_way(self) -> VaryWay:
        """What the run needs beside the prompt; an unedited text of PxC says which picture it was written for."""
        if self.v_mode.get() != "vary":
            return VaryWay()
        text, key = self._vary_text
        own = self.t_prompt.get("1.0", "end").strip()
        writer = manifest.VARY_WRITERS.get(self.v_model.get(), "")
        writer = (self.inv.found(writer) if self.inv is not None else "") or writer
        return VaryWay(on=True, writer=writer, written_for=key if own and own == text else "")

    def _on_described(self, text: str, key: str):
        """PxC wrote the prompt of a Vary run: shown in the field, unless something was typed there meanwhile."""
        if self.v_mode.get() != "vary":
            return
        if self.t_prompt.get("1.0", "end").strip() not in ("", self._vary_text[0]):
            return
        self._replace_prompt(text)
        self._vary_text = (text.strip(), key)
