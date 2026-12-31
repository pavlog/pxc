"""Results that never go into the picture: Fill with PxC's red outline still in it, Expand with the margin still empty.
The bridge runs once more with a new seed, then it says so."""

from __future__ import annotations

import numpy as np
from PIL import Image

from . import imaging

MARGIN_LEFT = "The model left the new area empty twice. Click Generate again, or extend the picture in smaller steps."


def margin_left(after: Image.Image, kept: tuple, color: tuple, before: Image.Image) -> bool:
    """Expand: the flat margin (`color`) around the picture came back on at least one side. `kept`: where the picture
    lies in `after` (x0, y0, x1, y1); `before`: what the model got, in the same size. A side whose neighbouring strip of
    the picture has that colour itself (a product on white, snow) is not counted: there it is the right filling."""
    w, h = after.size
    x0, y0 = (max(0, round(v)) for v in kept[:2])
    x1, y1 = min(w, round(kept[2])), min(h, round(kept[3]))
    strip = max(4, min(w, h) // 40)

    def flat(im: Image.Image, box: tuple) -> float:
        part = np.asarray(im.convert("RGB").crop(box)).astype(int)
        return float((np.abs(part - np.array(color)).max(axis=-1) <= 10).mean())

    gap = 3  # the blurred edge of the scaled picture
    sides = (
        ((0, 0, x0, h), (x0 + gap, y0, x0 + gap + strip, y1)),
        ((x1, 0, w, h), (x1 - gap - strip, y0, x1 - gap, y1)),
        ((0, 0, w, y0), (x0, y0 + gap, x1, y0 + gap + strip)),
        ((0, y1, w, h), (x0, y1 - gap - strip, x1, y1 - gap)),
    )
    return any(
        new[2] - new[0] >= 4 and new[3] - new[1] >= 4 and flat(after, new) > 0.5 and flat(before, edge) < 0.25
        for new, edge in sides
    )


def check(job, crop: "Image.Image | None", width: int, outline_text: str) -> "tuple | None":
    """(the test for a result, the message after the last try, the line while it tries again); None = nothing to test.
    `job`: bridge.Job; `crop`: what the model got, without the outline; `outline_text`: set for a Fill with the outline,
    whose half thickness is `width`."""
    if crop is None:
        return None
    if outline_text:
        sel = job.mask.crop(job.region.pil()).resize(crop.size, Image.Resampling.NEAREST)
        return lambda im: imaging.outline_left(im, sel, width, crop), outline_text, "Red mark still there"
    if not job.margin or job.keep is None:
        return None
    sx, sy = crop.width / job.region.w, crop.height / job.region.h
    x, y = job.keep.x - job.region.x, job.keep.y - job.region.y
    kept = (x * sx, y * sy, (x + job.keep.w) * sx, (y + job.keep.h) * sy)
    return (
        lambda im: margin_left(im if im.size == crop.size else im.resize(crop.size), kept, job.margin, crop),
        MARGIN_LEFT,
        "New area still empty",
    )
