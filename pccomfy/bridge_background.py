"""Replace Background in the bridge: RMBG-3.0 cuts the subject out, the model paints the picture on the new background,
and both go into PhotoCraft as layers of one group (background.py holds the picture work)."""

from __future__ import annotations

import hashlib
import time

from PIL import Image, ImageChops

from . import background, colorprofile, imaging, workflows
from .bridge import BridgeError, group_title

CUT_MODEL = "rmbg3"
CUT_STATUS = "Cutting out your subject"
NO_BACKGROUND = "Describe the new background in the prompt."
NO_SUBJECT = 'No subject was found in this picture. Say in "Made of" what to keep.'


def _children(layers, group) -> list:
    """What is in the layer group with this id, wherever the group stands; [] when it is gone."""
    for lay in layers or ():
        if group is not None and lay.get("id") == group:
            return lay.get("children") or []
        found = _children(lay.get("children"), group)
        if found:
            return found
    return []


# a mixin: its methods and attributes are the bridge's own
class BackgroundMixin:  # pylint: disable=too-few-public-methods
    """The two steps a Replace Background run has more than an Edit: the cut-out before it, the layers after it."""

    def _cut_subject(self, req, src: Image.Image, progress) -> Image.Image:
        """What stays of `src`, as a selection in its size. The last one is kept by its picture and note, so a second
        run with another background does not cut again."""
        key = hashlib.sha1(src.tobytes()).hexdigest() + "|" + " ".join(req.background.note.split())
        if self._cut_last[0] == key:
            return self._cut_last[1]

        def say(_fraction, _text, **_kw):
            progress(0.0, CUT_STATUS, phase="prepare")

        say(0.0, "")
        wf = workflows.cutout_model(CUT_MODEL)[3]
        cut = self._cut_out(imaging.to_rgb(src), say, wf, (req.background.note, False))
        sel = cut.getchannel("A")
        if sel.size != src.size:
            sel = sel.resize(src.size, Image.Resampling.LANCZOS)
        if src.mode == "RGBA":
            sel = ImageChops.multiply(sel, src.getchannel("A"))
        if imaging.mask_bbox(sel, 25) is None:
            raise BridgeError(NO_SUBJECT)
        self._cut_last = (key, sel)
        return sel

    def _new_background(self, job, raw: Image.Image) -> Image.Image:
        """The model's picture in the document's size, its subject under the original one. The last one is kept: the
        queue needs it twice, for its file and for the layer."""
        kept = self._aligned_last
        if kept[0] is not raw:
            t0 = time.monotonic()
            photo = imaging.to_rgb(job.src)
            full = raw.convert("RGB").resize(photo.size, Image.Resampling.LANCZOS)
            im, info = background.align(full, photo, job.cutout)
            self._tlog("background_align", t0, **info)
            kept = self._aligned_last = (raw, im)
        return kept[1]

    def background_picture(self, job, raw: Image.Image) -> Image.Image:
        """Both layers in one picture, for a result that goes into a file."""
        subject = background.true_colours(imaging.to_rgb(job.src), job.cutout)
        return Image.composite(subject, self._new_background(job, raw), job.cutout)

    # pylint: disable-next=too-many-arguments,too-many-positional-arguments
    def _join_background(self, req, job, pics, orig: int, title: str, tag: str) -> "dict | None":
        """A later picture of the same ×n: its background goes hidden into the group of the first one, above the other
        backgrounds, and the user's active layer stays. None = no such group (any more): it gets a group of its own."""
        group, subject, mine = self._background_groups.get(req.background.series, (None, None, []))
        doc = self.pc.document()
        inside = [lay.get("id") for lay in _children(doc.get("layers"), group)]
        below = next((lid for lid in inside if lid in mine), None)  # the list starts with the top layer
        if len(pics) != 1 or subject not in inside or below is None:
            return None
        self.pc.execute("layer.select", {"layer": below})
        im = colorprofile.tagged(self._new_background(job, pics[0]), job.profile)
        layer = self._import(orig, im, imaging.Box(0, 0, *job.canvas), "none", title, tag, 0, hidden=True)
        mine.append(layer)
        if doc.get("activeLayer") is not None:
            self._try("layer.select", {"layer": doc["activeLayer"]})
        return {"layers": [layer], "group": group, "joined": True}

    # takes what Bridge._place has at hand
    # pylint: disable-next=too-many-arguments,too-many-positional-arguments,too-many-locals
    def _place_background(self, req, p, out, orig: int, tag: str, progress) -> dict:
        """The new background(s) and one original subject on top, in one group; only the first background shows."""
        job = out.job
        region = imaging.Box(0, 0, *job.canvas)
        pics = [im for _label, ims in out.results for im in ims]
        if not pics:
            raise BridgeError("ComfyUI returned no picture.")
        title = f"{req.preset} #{req.run_no}" if req.preset else f"AI background: {p.prompt.strip()[:40]} [{p.seed}]"
        subject = colorprofile.tagged(background.true_colours(imaging.to_rgb(job.src), job.cutout), job.profile)
        joined = self._join_background(req, job, pics, orig, title, tag)
        if joined is not None:
            self._autosave_kept(
                req.autosave,
                job.src,
                [(Image.composite(subject, self._new_background(job, pics[0]), job.cutout), region, None, p.seed)]
                if req.autosave
                else [],
                progress,
                job.profile,
            )
            progress(1.0, f"Done (seed {p.seed})", phase="place")
            return {"seed": p.seed, **joined}
        layers, stays = [], []
        above = self._stack_top()
        for i in reversed(range(len(pics))):
            im = colorprofile.tagged(self._new_background(job, pics[i]), job.profile)
            name = title + (f".{i + 1}" if len(pics) > 1 else "")
            layers.insert(
                0,
                self._import(orig, im, region, "none", name, tag, i, hidden=i > 0, above=None if layers else above),
            )
            if req.autosave:
                stays.append((Image.composite(subject, im, job.cutout), region, None, p.seed))
        top = self._import(orig, subject, region, "soft", "Subject", tag, len(pics), layer_mask=job.cutout)
        layers.insert(0, top)
        group = self._group(layers, group_title(req, "Replace Background"))
        if req.background.series and group is not None:
            self._background_groups[req.background.series] = (group, top, layers[1:])
        self._autosave_kept(req.autosave, job.src, stays, progress, job.profile)
        progress(1.0, f"Done (seed {p.seed})", phase="place")
        return {"seed": p.seed, "layers": layers, "group": group}
