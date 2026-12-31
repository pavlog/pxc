"""Harmonize in the bridge: the top layer is the object, everything visible below it the picture. The model gets the
crop around the object, and its result goes on top as a layer of its own (harmonize.py holds the picture work)."""

from __future__ import annotations

import time

from PIL import Image, ImageChops

from . import harmonize, imaging, workflows

NO_OBJECT = "Harmonize needs two layers: your cut-out object on top and the picture below it."
NOTHING_SEEN = "The top layer shows nothing in this picture. Put your cut-out object on the top layer."
NOT_CUT_OUT = "The top layer covers the whole picture. Cut your object out first (Cut out in PxC), then run Harmonize."


# a mixin: its methods and attributes are the bridge's own
class HarmonizeMixin:  # pylint: disable=too-few-public-methods
    """What a Harmonize run has more than an Edit: the object's place before it, the way back after it."""

    def _take_object(self, orig: int, tag: str) -> tuple[Image.Image, Image.Image, list]:
        """(the picture with the object, the object as a mask, the ids of earlier results on top, left out)."""
        layers = [lay for lay in self.pc.document().get("layers", []) if isinstance(lay, dict)]
        shown = self._layer_states(layers)
        old, top, below = harmonize.find_object(
            [(str(lay.get("name") or ""), shown.get(lay.get("id"), True)) for lay in layers]
        )
        if top is None or not below:
            raise harmonize.NoObject(NO_OBJECT)
        seen, _ = self._export(orig, tag, need_mask=False, drop=tuple(old))
        rest, _ = self._export(orig, f"{tag}b", need_mask=False, drop=(*old, top))
        mask = harmonize.object_mask(seen, rest)
        if imaging.mask_bbox(mask) is None:
            raise harmonize.NoObject(NOTHING_SEEN)
        if harmonize.covers_all(mask):
            raise harmonize.NoObject(NOT_CUT_OUT)
        return seen, mask, [layers[i]["id"] for i in old if "id" in layers[i]]

    @staticmethod
    def _plan_object(req, p, job, mask: Image.Image) -> None:
        """The run's crop and size: the object with room around it (Context) for its shadow."""
        job.object = mask
        job.region = harmonize.crop_box(imaging.mask_bbox(mask), job.canvas, req.context)
        mult = max(workflows.size_multiple(workflows.load_template(w)) for w in job.wf_paths)
        job.size = p.width, p.height = harmonize.send_size(job.region.w, job.region.h, mult)

    def _object_back(self, req, job, out: Image.Image) -> tuple[Image.Image, "Image.Image | None", bool]:
        """The model's picture as the layer shows it, and the layer's mask: the whole picture without one, or
        (own_layer) the crop with a mask round the object and its shadow. And whether the crop cut the shadow off."""
        t0 = time.monotonic()
        box = job.region.pil()
        crop, mask = imaging.to_rgb(job.src).crop(box), job.object.crop(box)
        im, info = harmonize.put_back(out, crop, mask)
        thin = harmonize.border_mask(job.region, job.canvas, harmonize.BORDER_SHADOW)
        shape = harmonize.own_mask(im, crop, mask)
        cut = harmonize.shadow_cut(im, crop, shape, job.region, job.canvas)
        shape = ImageChops.multiply(shape, thin)
        if req.harmonize.own_layer:
            got = im, shape, cut
        else:
            border = harmonize.shadow_border(shape, job.region, job.canvas)
            got = harmonize.whole_picture(job.src, im, job.region, border), None, cut
        self._tlog("harmonize_back", t0, cut=cut, **info)
        return got

    def _hide_old(self, layers) -> None:
        """Earlier results are hidden once a new one stays: with the object moved they would show it twice."""
        for lid in layers or ():
            if self._layer_states(self.pc.document().get("layers")).get(lid):
                self._try("layer.hideLayers", {"layer": lid})
