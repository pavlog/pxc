"""The menu "⋯" of the page "Other settings": everything on the page back to how it was when PxC started, or to the
factory settings. Both ask first. What has its own place stays: model links, saved page settings, hidden models."""

from __future__ import annotations

import tkinter as tk

from . import comfydir, comfystart, jobqueue, savefile, update
from .gui_common import cfgmod
from .gui_lora import LORA_WORDS_AUTO, LORAS_OFF
from .gui_tips import HIDE_KEY
from .gui_variants import CHOICE_KEY, CHOICE_MODES, CHOICE_START_KEY, choice_start

URL_KEY, SCALE_KEY = "comfyui_url", "ui_scale"
# every setting a control of the page writes (tests/test_other_reset.py compares them with the page)
PAGE_KEYS = (
    update.KEY_OFF,
    URL_KEY,
    jobqueue.OWNER_SETTING,
    comfystart.KEY_FILE,
    comfystart.KEY_AUTO,
    comfydir.YAML_KEY,
    CHOICE_KEY,
    CHOICE_START_KEY,
    SCALE_KEY,
    HIDE_KEY,
    savefile.SAVE_FOLDER_KEY,
    savefile.SAVE_FORMAT_KEY,
    savefile.SAVE_PATTERN_KEY,
    savefile.SAVE_AUTO_KEY,
    savefile.SAVE_AUTO_MODES_KEY,
    LORAS_OFF,
    LORA_WORDS_AUTO,
)
STARTUP_LABEL, DEFAULT_LABEL = "Reset to startup settings", "Reset to defaults"
STARTUP_TIP = "Everything on this page as it was when PxC started. Asks first."
DEFAULT_TIP = "Everything on this page back to the PxC standard settings. Asks first."
STARTUP_ASK = "Put everything on this page back to how it was when PxC started?"
DEFAULT_ASK = "Put everything on this page back to the PxC standard settings?"
ASK_DETAIL = (
    "This includes the ComfyUI address, the ComfyUI start file and the folder for saved images.\n\n"
    "Model links, saved page settings and hidden models stay as they are."
)


def page_settings() -> dict:
    """The settings of the page that differ from the factory ones (an empty list or text counts as not set)."""
    saved = cfgmod.load_settings()
    return {k: saved[k] for k in PAGE_KEYS if saved.get(k)}


class OtherResetMixin:  # pylint: disable=too-few-public-methods  # a part of App
    """The two resets of Other settings and their menu entries."""

    def _other_remember(self):
        """At the start: the settings "Reset to startup settings" goes back to."""
        self._other_start = page_settings()

    def _other_menu_entries(self) -> list:
        """The entries of "⋯" on Other settings, like _links_menu_entries: (label, command, usable now, tooltip)."""
        now = page_settings()
        return [
            (STARTUP_LABEL, self._other_to_startup, now != self._other_start, STARTUP_TIP),
            (DEFAULT_LABEL, self._other_to_defaults, bool(now), DEFAULT_TIP),
        ]

    def _other_to_startup(self):
        def go():
            self._other_apply(self._other_start)
            self._status("Other settings are as they were when PxC started.")

        self.ask_first(STARTUP_LABEL, f"{STARTUP_ASK}\n\n{ASK_DETAIL}", "Reset", go)

    def _other_to_defaults(self):
        def go():
            self._other_apply({})
            self._status("Other settings are back to the PxC standard settings.")

        self.ask_first(DEFAULT_LABEL, f"{DEFAULT_ASK}\n\n{ASK_DETAIL}", "Reset", go)

    def _other_apply(self, want: dict):
        """Writes the settings of the page, lets what runs already follow, then builds the page anew."""
        before = page_settings()
        for key in PAGE_KEYS:
            if cfgmod.get_setting(key) != want.get(key):
                cfgmod.set_setting(key, want.get(key))
        changed = {k for k in PAGE_KEYS if before.get(k) != want.get(k)}
        self._other_redraw(changed)
        if jobqueue.OWNER_SETTING in changed:
            self.runner.owner = self.comfy.owner = jobqueue.owner_name()
        if CHOICE_START_KEY in changed and self.v_mode.get() in CHOICE_MODES:
            self.v_variants.set(choice_start())
        if LORAS_OFF in changed:
            self._show_loras()
            if getattr(self, "_sized", False):
                self._fit_height()
        if comfydir.YAML_KEY in changed:
            self._extra_yaml_changed()
        if URL_KEY in changed:
            self._comfy_root_reset()
            self.refresh()

    def _other_redraw(self, changed: set):
        """The page with the new values. The address is taken over first: the page shows the one in use."""
        if URL_KEY in changed:
            self.comfy.set_url(cfgmod.get_setting(URL_KEY) or self.cfg["comfyui"]["url"])
        if self._settings_win is None:
            return
        try:
            # a focused start file field saves its text when it goes: it must hold the new one
            self.v_comfy_auto.set(comfystart.autostart_on())
            self.v_comfy_start.set(comfystart.start_file())
            rows = self._other_page["rows"]
            for w in rows.winfo_children():
                w.destroy()
            self._other_settings(rows)
            if SCALE_KEY in changed:
                self._ui_scale_note()
            self._settings_fit_soon()
        except tk.TclError:
            pass
