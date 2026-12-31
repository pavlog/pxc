"""Fonts to measure text with, at exactly the size the window draws them in.

tkinter's Font(font=...) goes through Tk's "font actual". On X11 that turns a size in pixels into points with the wrong
factor once ``tk scaling`` was changed: at an Interface scale of 60 % a text measured 1.7 times too wide, at 200 % half
as wide. A Font made from family and size measures what a label shows."""

from __future__ import annotations

import tkinter as tk


def parts(spec, root: tk.Misc) -> "tuple[str, int, tuple[str, ...]] | None":
    """(family, size, styles) of a font given as a tuple or as Tk's text for one; None for a named font."""
    try:
        items = spec if isinstance(spec, (tuple, list)) else root.tk.splitlist(spec)
        if len(items) < 2:
            return None
        return str(items[0]), int(str(items[1])), tuple(" ".join(str(i) for i in items[2:]).split())
    except (AttributeError, TypeError, ValueError):
        return None  # the stubbed Tk of the tests


def make(spec, root: "tk.Misc | None" = None):
    """The Font for `spec`: a tuple of gui_common.font, what a ttk style names, or a named font."""
    # pylint: disable-next=import-outside-toplevel  # the tests put a stubbed tkinter in its place
    from tkinter import font as tkfont

    if root is None:
        root = tk._get_default_root("use font")  # pylint: disable=protected-access  # as tkinter's own Font does
    found = parts(spec, root)
    if found is None:
        return tkfont.Font(root=root, font=spec)
    family, size, styles = found
    return tkfont.Font(root=root, family=family, size=size, weight="bold" if "bold" in styles else "normal")
