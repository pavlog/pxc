"""Harmonize in the window: the tick for a layer of its own under the prompt (bridge_harmonize.py runs it)."""

import tkinter as tk
from tkinter import ttk

from .gui_common import Tooltip
from .harmonize import HarmonizeWay

OWN_LAYER_LABEL = "Keep object on its own layer (with mask)"
OWN_LAYER_TIP = (
    "On: the new layer shows only the object and its shadow, with a layer mask you can paint on; the picture below "
    "stays as it is. Off: the new layer is the whole picture, with the object blended in."
)


# a mixin: its methods and attributes are the window's own
class HarmonizeRowMixin:  # pylint: disable=too-few-public-methods
    """The function Harmonize."""

    def _build_harmonize_row(self, parent):
        self.v_own_layer = tk.BooleanVar(value=False)
        f = self.f_harmonize = ttk.Frame(parent)
        self.cb_own_layer = ttk.Checkbutton(f, text=OWN_LAYER_LABEL, variable=self.v_own_layer)
        self.cb_own_layer.pack(side="left")
        Tooltip(self.cb_own_layer, OWN_LAYER_TIP)

    def _update_harmonize_row(self):
        """The row stands under the prompt, only in Harmonize."""
        if self.v_mode.get() == "harmonize":
            self.f_harmonize.pack(fill="x", padx=10, pady=4, after=self._below_prompt())
        else:
            self.f_harmonize.pack_forget()

    def _harmonize_way(self) -> HarmonizeWay:
        on = self.v_mode.get() == "harmonize"
        return HarmonizeWay(on=on, own_layer=on and bool(self.v_own_layer.get()))
