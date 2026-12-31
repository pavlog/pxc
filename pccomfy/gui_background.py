"""Replace Background in the window: the field "Made of" under the prompt (bridge_background.py runs it)."""

import dataclasses
import tkinter as tk
import uuid
from tkinter import ttk

from .background import BackgroundWay
from .gui_common import PANEL, Tooltip, font, tab_leaves
from .gui_pick import RMBG3_NOTE_PLACEHOLDER

MADE_OF_LABEL = "Made of"
MADE_OF_TIP = (
    "Optional: what the object is or what it is made of. Experimental for glass and other see-through objects: "
    "the old background can still show through."
)
MADE_OF_LINES = 6  # the field grows with its text up to this many lines


# a mixin: its methods and attributes are the window's own
class BackgroundRowMixin:  # pylint: disable=too-few-public-methods
    """The function Replace Background."""

    def _build_background_row(self, parent):
        self.v_made_of = tk.StringVar()
        f = self.f_background = ttk.Frame(parent)
        f.lift(self.f_prompt)  # Tk's Tab order is the stacking order: from the prompt straight to "Made of"
        f.columnconfigure(1, weight=1)
        label = ttk.Label(f, text=MADE_OF_LABEL, image=self._flask_photo(), compound="right")
        label.grid(row=0, column=0, sticky="nw", padx=(0, 8), pady=self._keep(4))
        t = self.e_made_of = self._text(f, 1)
        t.grid(row=0, column=1, sticky="ew")
        self._entry_placeholder(t, self.v_made_of, RMBG3_NOTE_PLACEHOLDER, bg=PANEL, font=font(10), x=2)
        for w in (label, t):
            Tooltip(w, MADE_OF_TIP)
        t.bind("<Return>", lambda e: "break")  # one text without line breaks: a long one wraps by itself
        tab_leaves(t)
        t.bind("<<Modified>>", lambda e: self._made_of_typed(), add="+")
        t.bind("<Configure>", lambda e: self._made_of_fit(), add="+")
        self.v_made_of.trace_add("write", lambda *a: self._made_of_show())

    def _made_of_typed(self):
        """The field changed: its text goes into v_made_of (a pasted line break becomes a space)."""
        t = self.e_made_of
        if not t.edit_modified():
            return
        t.edit_modified(False)
        text = " ".join(t.get("1.0", "end-1c").split("\n"))
        if text != self.v_made_of.get():
            self.v_made_of.set(text)
        self._made_of_fit()

    def _made_of_show(self):
        """v_made_of was set (typed, from the history, or emptied): the field shows it."""
        t, text = self.e_made_of, self.v_made_of.get()
        if t.get("1.0", "end-1c") != text:
            t.delete("1.0", "end")
            t.insert("1.0", text)

    def _made_of_fit(self):
        """As many lines as the wrapped text needs."""
        t = self.e_made_of
        try:
            shown = t.count("1.0", "end", "displaylines")
            lines = shown[0] if isinstance(shown, tuple) else shown
            want = max(1, min(MADE_OF_LINES, int(lines or 1)))
            if int(t.cget("height")) != want:
                t.configure(height=want)
        except (tk.TclError, TypeError, ValueError):
            pass

    def _update_background_row(self):
        """The row stands under the prompt, only in Replace Background; its text belongs to one picture, like the prompt
        there: leaving the function drops it."""
        if self.v_mode.get() == "background":
            self.f_background.pack(fill="x", padx=10, pady=4, after=self._below_prompt())
        else:
            self.f_background.pack_forget()
            self.v_made_of.set("")

    def _background_way(self) -> BackgroundWay:
        """What the run needs beside the prompt."""
        if self.v_mode.get() != "background":
            return BackgroundWay()
        return BackgroundWay(on=True, note=self.v_made_of.get().strip())

    def _new_background_series(self, req):
        """A run of ×n starts: its pictures carry one id, so that all their backgrounds come into one group."""
        self._background_series = uuid.uuid4().hex
        if req.background.on:
            req.background = dataclasses.replace(req.background, series=self._background_series)

    def _queued_request(self, rest: int):
        """The request for the queue; `rest`: the other pictures of the direct ×n that has just started."""
        req = self._request()
        if not rest:
            self._new_background_series(req)
        elif req.background.on:
            req.background = dataclasses.replace(req.background, series=self._background_series)
        return req
