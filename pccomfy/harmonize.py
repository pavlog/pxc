"""Harmonize (docs/plan/harmonize.md): the light, colours and shadow of the top layer, a cut-out object, are matched
to the picture below it. Pure picture work; Bridge (bridge_harmonize.py) runs it."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageChops, ImageFilter

from . import imaging

SEND_MP = (2.0, 3.0)  # the crop goes out within these; the rated rounds ran so, a small crop is enlarged
BORDER = 0.12  # the soft border of the result, share of the crop's shorter side
BORDER_SHADOW = 0.03  # the same where the object's shadow runs into it: the wide one faded the shadow out
# the crop's room above, beside and below the object, in parts of Context: shadows fall down and to the sides
ROOM_TOP, ROOM_SIDE, ROOM_BOTTOM = 0.6, 1.3, 2.0
DRIFT_MOST = 0.03  # a larger move (share of the shorter side) is not taken back
SEEN = 6  # levels: a pixel the top layer changes by less does not count as the object
CHANGED = (5.0, 8.0)  # levels: from here on, and over this many, a change beside the object counts as its shadow
SPOT, STRONG = 24, 200  # of 255 in the mask: a spot starts at the first, and counts on its own from the second on
SHADOW_SIDE = 500  # px: the longer side the shadow is looked for at; the redrawn texture evens out
CUT_DARK, CUT_SHARE = 20, 0.05  # a shadow this many levels dark on this share of a side of the crop is cut off
WHOLE = 0.97  # an object that covers more of the picture is no cut-out

# a result of this function by its layer's name: "Qwen Image 2.1 Harmonize #3.1", the group "Harmonize 3"
_RESULT = re.compile(r"(?:^| )harmonize(?: \[[^\]]*\])?(?::| #?\d)", re.I)


class NoObject(ValueError):
    """The document has no object to harmonize; the text says why, for the user."""


@dataclass(frozen=True)
class HarmonizeWay:
    """What a Harmonize run carries beside the prompt (one group of bridge.Request)."""

    on: bool = False
    own_layer: bool = False  # only the object and its shadow, with a layer mask; off = the whole picture


def find_object(layers: list[tuple[str, bool]]) -> tuple[list[int], int | None, bool]:
    """From (name, visible) of the document's layers, the top one first: (the visible results of earlier runs on top,
    which count as not there, the object's place, whether a visible layer lies below it)."""
    old: list[int] = []
    for i, (name, visible) in enumerate(layers):
        if not visible:
            continue
        if _RESULT.search(name):
            old.append(i)
            continue
        return old, i, any(seen for _name, seen in layers[i + 1 :])
    return old, None, False


def object_mask(seen: Image.Image, below: Image.Image) -> Image.Image:
    """Where the top layer changes the picture (L, white = the object): the same for a layer with a mask, a group or an
    effect, whose own transparency would not tell it."""
    diff = ImageChops.difference(imaging.to_rgb(seen), imaging.to_rgb(below))
    most = ImageChops.lighter(ImageChops.lighter(*diff.split()[:2]), diff.getchannel(2))
    # single pixels of noise would widen the crop
    return most.point(lambda v: 255 if v >= SEEN else 0).filter(ImageFilter.MedianFilter(3))


def covers_all(mask: Image.Image) -> bool:
    """The object fills the picture: a photo, no cut-out."""
    return (np.asarray(mask) > 127).mean() > WHOLE


def crop_box(b: imaging.Box, canvas: tuple[int, int], context: float) -> imaging.Box:
    """The crop round the object `b`: Context is a share of its longer side, more of it below, where shadows fall."""
    side = max(b.w, b.h)
    top, beside, below = (max(32, round(context * part * side)) for part in (ROOM_TOP, ROOM_SIDE, ROOM_BOTTOM))
    x0, y0 = max(0, b.x - beside), max(0, b.y - top)
    x1, y1 = min(canvas[0], b.x + b.w + beside), min(canvas[1], b.y + b.h + below)
    return imaging.Box(x0, y0, x1 - x0, y1 - y0)


def send_size(w: int, h: int, multiple: int) -> tuple[int, int]:
    """The size the model draws a crop of w x h in."""
    area = w * h / 1e6
    k = math.sqrt(min(max(area, SEND_MP[0]), SEND_MP[1]) / area)
    return tuple(max(multiple, int(v * k) // multiple * multiple) for v in (w, h))


def border_mask(region: imaging.Box, canvas: tuple[int, int], part: float = BORDER) -> Image.Image:
    """The result's layer mask: opaque, fading out towards the sides of the crop that lie inside the picture."""
    w, h = region.w, region.h
    d = max(1.0, part * min(w, h))

    def ramp(n: int, start: bool, end: bool) -> np.ndarray:
        x, out = np.arange(n, dtype=np.float32), np.ones(n, dtype=np.float32)
        if start:
            out = np.minimum(out, x / d)
        if end:
            out = np.minimum(out, (n - 1 - x) / d)
        return out

    across = ramp(w, region.x > 0, region.x + w < canvas[0])
    down = ramp(h, region.y > 0, region.y + h < canvas[1])
    f = np.minimum(across[None, :], down[:, None])
    return Image.fromarray(np.rint(255 * f * f * (3 - 2 * f)).astype(np.uint8))


def _joined(change: Image.Image, body: Image.Image) -> Image.Image:
    """`change` without the spots that neither touch the object nor are strong: Qwen draws a wall a little anew."""
    room = change.point(lambda v: 255 if v > SPOT else 0)
    seed = ImageChops.lighter(body, change.point(lambda v: 255 if v >= STRONG else 0))
    grown = ImageChops.darker(seed.filter(ImageFilter.MaxFilter(5)), room)
    while True:
        wider = ImageChops.darker(grown.filter(ImageFilter.MaxFilter(5)), room)
        if wider.tobytes() == grown.tobytes():
            break
        grown = wider
    return ImageChops.darker(change, grown.filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(2)))


def own_mask(im: Image.Image, crop: Image.Image, mask: Image.Image) -> Image.Image:
    """The layer mask that shows only the object and what the model changed round it (its shadow, a reflection), without
    the soft border."""
    k = min(1.0, SHADOW_SIDE / max(crop.size))
    small = tuple(max(1, round(v * k)) for v in crop.size)

    def calm(pic: Image.Image) -> np.ndarray:
        return np.asarray(pic.resize(small, Image.Resampling.BOX).filter(ImageFilter.GaussianBlur(5)), np.float32)

    diff = np.abs(calm(im) - calm(crop)).max(axis=2)
    change = np.clip((diff - CHANGED[0]) / CHANGED[1], 0, 1) * 255
    shadow = Image.fromarray(change.astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
    body = mask.resize(small, Image.Resampling.BOX).point(lambda v: 255 if v > 20 else 0)
    body = body.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(2))
    return ImageChops.lighter(_joined(shadow, body), body).resize(crop.size, Image.Resampling.BICUBIC)


def shadow_cut(
    im: Image.Image, crop: Image.Image, shape: Image.Image, region: imaging.Box, canvas: tuple[int, int]
) -> bool:
    """The object's shadow (`shape`, from own_mask) reaches a side of the crop that lies inside the picture: the model
    had no room for the rest of it."""
    dark = ImageChops.subtract(crop.convert("L"), im.convert("L")).filter(
        ImageFilter.GaussianBlur(max(crop.size) / 125)
    )
    d = np.asarray(ImageChops.multiply(dark, shape), np.float32)
    n = max(2, round(0.01 * min(crop.size)))
    sides = (
        (region.x > 0, d[:, :n].mean(axis=1)),
        (region.y > 0, d[:n].mean(axis=0)),
        (region.x + region.w < canvas[0], d[:, -n:].mean(axis=1)),
        (region.y + region.h < canvas[1], d[-n:].mean(axis=0)),
    )
    return any(inside and (line > CUT_DARK).mean() >= CUT_SHARE for inside, line in sides)


def shadow_border(shape: Image.Image, region: imaging.Box, canvas: tuple[int, int]) -> Image.Image:
    """The soft border for the whole picture, narrow where the object and its shadow are (`shape`)."""
    return ImageChops.lighter(border_mask(region, canvas), shape)


def whole_picture(src: Image.Image, im: Image.Image, region: imaging.Box, border: Image.Image) -> Image.Image:
    """The document's picture with the result in place; what is see-through in it stays so."""
    out = imaging.to_rgb(src).copy()
    out.paste(im, (region.x, region.y), border)
    if src.mode == "RGBA" and src.getchannel("A").getextrema()[0] < 255:
        out.putalpha(src.getchannel("A"))
    return out


def put_back(out: Image.Image, crop: Image.Image, mask: Image.Image) -> tuple[Image.Image, dict]:
    """The model's picture `out` in the size of the `crop` it was made from, its small move and its change of tone taken
    back; both are measured beside the object (`mask`). And the numbers."""
    fit = imaging.drift_fit(out, crop, mask, DRIFT_MOST)
    tone = imaging.tone_offset(out, crop, mask)
    im = out.resize(crop.size, Image.Resampling.LANCZOS)
    if fit["state"] == "moved":
        im = imaging.undo_drift(im, (fit["cx"], fit["cy"]), out.size)
    if tone is not None:
        im = imaging.add_tone(im, tone)
    return im, {"drift": fit["state"], "drift_px": round(fit.get("px", 0.0), 1)}
