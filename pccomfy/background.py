"""Replace Background (docs/plan/hintergrund-ersetzen.md): the model repaints the whole picture on a new background, the
original subject goes back on top of it. Pure picture work; Bridge (bridge_background.py) runs it."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter

from . import imaging

SURE = 0.5  # the likeness from which the measurement of align counts
EXACT_PX = 4.2e6  # true_colours: a larger picture averages its nearby colours on a smaller copy (memory)
SOLID = 0.99  # a pixel of the selection from here on keeps its colour


@dataclass(frozen=True)
class BackgroundWay:
    """What a Replace Background run carries beside the prompt (one group of bridge.Request)."""

    on: bool = False
    note: str = ""  # "Made of": what the subject is made of, for RMBG-3.0
    series: str = ""  # the runs of one Generate with ×n carry the same id: their backgrounds share one group


def sentence(text: str) -> str:
    """The sentence of the rated probe: another wording needs a round of its own."""
    text = " ".join(text.split()).rstrip(" .!,;:")
    return f"Replace the background with {text}. Keep the main subject exactly as it is, same position and size."


def _edges(im: Image.Image) -> np.ndarray:
    """The brightness steps of `im` as complex numbers (their direction counts, the new light does not)."""
    gy, gx = np.gradient(np.asarray(im.convert("L").filter(ImageFilter.GaussianBlur(1)), dtype=np.float64))
    return gx + 1j * gy


def _fast_length(n: int) -> int:
    """The next length from `n` on that a Fourier transform is quick at (only the factors 2, 3 and 5)."""
    while True:
        rest = n
        for prime in (2, 3, 5):
            while rest % prime == 0:
                rest //= prime
        if rest == 1:
            return n
        n += 1


# one formula per name: split up, the measurement would be harder to follow
# pylint: disable-next=too-many-locals
def _best_fit(result, photo, sel, side: int, scales) -> tuple[float, float, float, float]:
    """(likeness 0 to 1, scale, dx, dy) of the scaled result that shows the subject best at its place in the photo,
    measured with the long side at `side` px; the move in px of the photo, at most 12 % of the long side."""
    k = side / max(photo.size)
    w, h = (max(1, round(v * k)) for v in photo.size)
    reach = round(0.12 * max(w, h))
    # room for the largest scale and the move: nothing that wraps around can lie on the subject
    box = tuple(_fast_length(round(v * max(scales)) + reach + 1) for v in (h, w))
    want = _edges(photo.resize((w, h), Image.Resampling.LANCZOS))
    # without its outline: there the new background changes the edges, which pulled the scale up by 0.4 %
    inner = sel.resize((w, h), Image.Resampling.BILINEAR).filter(ImageFilter.MinFilter(7))
    want *= np.asarray(inner) > 200
    f_want = np.conj(np.fft.fft2(want, box))
    f_area = np.conj(np.fft.fft2((np.abs(want) > 0).astype(float), box))
    near = np.zeros(box, dtype=bool)
    near[np.ix_(np.r_[0:reach, -reach:0], np.r_[0:reach, -reach:0])] = True
    best = (-1.0, 1.0, 0.0, 0.0)
    for s in scales:
        got = _edges(result.resize((round(w * s), round(h * s)), Image.Resampling.LANCZOS))
        match = np.real(np.fft.ifft2(np.fft.fft2(got, box) * f_want))
        power = np.real(np.fft.ifft2(np.fft.fft2(np.abs(got) ** 2, box) * f_area))
        like = match / np.sqrt(np.maximum(power, 1e-3 * power.max()) * (np.abs(want) ** 2).sum() + 1e-9)
        like[~near] = -1
        y, x = divmod(int(like.argmax()), box[1])
        if like[y, x] > best[0]:
            best = (float(like[y, x]), float(s), (x - box[1] * (x >= reach)) / k, (y - box[0] * (y >= reach)) / k)
    return best


# pylint: disable-next=too-many-locals  # the same: the plain names of the geometry
def align(result: Image.Image, photo: Image.Image, sel: Image.Image) -> tuple[Image.Image, dict]:
    """The model's picture (in the photo's size) scaled and moved so that its subject lies on the original one, and
    the numbers: the models draw the subject up to 5 % smaller. A subject drawn somewhere else cannot be measured
    ("unclear"): the picture stays as it is."""
    rough = _best_fit(result, photo, sel, 500, np.arange(0.90, 1.101, 0.01))
    like, s, dx, dy = _best_fit(result, photo, sel, 1000, rough[1] + np.arange(-0.0075, 0.0076, 0.0025))
    left, top, right, bottom = sel.point(lambda v: 255 * (v > 127)).getbbox() or (0, 0, *photo.size)
    cx, cy = (left + right) / 2, (top + bottom) / 2
    move = math.hypot((cx + dx) / s - cx, (cy + dy) / s - cy)
    still = abs(s - 1) < 0.002 and move < 1
    info = {"drift": "unclear" if like < SURE else "still" if still else "moved", "likeness": round(like, 2)}
    info |= {"drift_px": round(move, 1), "subject_scale": round(1 / s, 4)}
    if info["drift"] != "moved":
        return result, info
    data = (1 / s, 0, dx / s, 0, 1 / s, dy / s)
    moved = result.transform(photo.size, Image.Transform.AFFINE, data, Image.Resampling.BICUBIC)
    inside = Image.new("L", result.size, 255).transform(photo.size, Image.Transform.AFFINE, data)
    return Image.composite(moved, result, inside), info


def _enlarged(a: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    """A colour field in another size, without rounding to whole levels."""
    parts = [Image.fromarray(a[..., c]).resize(size, Image.Resampling.BILINEAR) for c in range(3)]
    return np.stack([np.asarray(x) for x in parts], axis=-1)


def _nearby_colours(photo: Image.Image, sel: Image.Image) -> tuple[np.ndarray, np.ndarray]:
    """(subject colour, old background colour) around every pixel: averaged wide, then narrow (blur fusion)."""
    w, h = photo.size
    k = min(1.0, math.sqrt(EXACT_PX / (w * h)))
    small = (max(1, round(w * k)), max(1, round(h * k)))
    if k < 1:
        photo = photo.resize(small, Image.Resampling.BOX)
        sel = sel.resize(small, Image.Resampling.BOX)
    full = np.asarray(photo, dtype=np.float32)
    a = (np.asarray(sel, dtype=np.float32) / 255)[..., None]
    fore = back = full
    near_f = near_b = full
    for radius in (45, 4):
        r = max(1, round(radius * k))
        near_f = imaging.box_blur(fore * a, r) / (imaging.box_blur(a, r) + 1e-5)
        near_b = imaging.box_blur(back * (1 - a), r) / (imaging.box_blur(1 - a, r) + 1e-5)
        fore, back = near_f + a * (full - a * near_f - (1 - a) * near_b), near_b
    if k < 1:
        near_f, near_b = _enlarged(near_f, (w, h)), _enlarged(near_b, (w, h))
    return near_f, near_b


def true_colours(photo: Image.Image, sel: Image.Image) -> Image.Image:
    """The photo with the old background's colour taken out of the half see-through pixels of the selection. A solid
    pixel stays as it is, which imaging.defringe does not promise; so does one outside: painted into the
    layer mask later, it shows the photo."""
    photo = photo.convert("RGB")
    near_f, near_b = _nearby_colours(photo, sel)
    full = np.asarray(photo, dtype=np.float32)
    a = (np.asarray(sel, dtype=np.float32) / 255)[..., None]
    fore = near_f + a * (full - a * near_f - (1 - a) * near_b)
    out = np.where((a >= SOLID) | (a == 0), full, fore)
    return Image.fromarray(np.clip(out, 0, 255).round().astype(np.uint8))
