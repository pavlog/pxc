"""Smart resolution (docs/plan/qualitaet-hinweis.md): how many pixels the crop around the selection gets at the model.

One calculation for both sides, so that what the window shows before Generate is what the run sends: `Bridge._plan`
takes the size from here, and the window grades the same size with a word and a coloured dot.

A scale from 1 (Fast) to 4 multiplies the area the function sends today; Ideogram 4.6's slider moves it without steps
(the three Levels are the old steps, still read from pages saved with them). Never above the crop's own size and never
above a model's own limit. k is the linear factor model pixels / crop pixels: the model
paints the crop k times as wide and high, and PxC enlarges the result by 1 / k, which looks softer the smaller k is."""

import math
from dataclasses import dataclass
from enum import IntEnum

from . import imaging
from .enums import StrEnum


class Level(IntEnum):
    """A slider step: the factor on Fast's area."""

    FAST = 1
    BALANCED = 2
    QUALITY = 4


SCALE_MIN, SCALE_MAX = 1.0, 4.0  # the slider's ends: Fast and four times its area


class Grade(StrEnum):
    """How sharp the selection comes back at a level (the word next to the slider)."""

    SHARP = "sharp"
    SLIGHTLY_SOFT = "slightly soft"
    SOFT = "soft"


SHARP_K = 0.6  # rated probe 19.12.: from k 0.6 on 12 of 14 sharp, at 0.5 7 of 13, at 0.35 5 of 14
# Ideogram probe "Zwischen" 22.12.: sharp 6 of 6 at k 0.85, as at 1.0, and about a third faster; 3 of 6 at 0.7
SHARP_K_BY_MODEL = {"ideogram46": 0.85}
SOFT_K = 0.4  # below it "deutlich weich" begins (3 of 14 at 0.35, none at 0.5)
SOFT_K_BY_MODEL = {"ideogram46": 0.65}  # the same round: "deutlich weich" 4 of 6 at k 0.5, none at 0.7
EDIT_FAST_MP = 2.0  # Edit's Fast: as "Original size" did with its start value, the crop up to 2 MP, never below base²
# a model's own limit (not the GPU's): MiniMax and Flux 3 have not been tried above it
CAP_MP_BY_MODEL = {"minimax": 8.0, "flux3": 8.0}


@dataclass(frozen=True)
class Spec:
    """What a model and function send at Fast: base_res² (Fill, Remove) or, `edit`, the crop up to EDIT_FAST_MP;
    `cap_mp` is a ceiling for Balanced and Quality, `multiple` the graph's size step."""

    base_res: int
    edit: bool = False
    cap_mp: "float | None" = None
    multiple: int = 16


def sharp_k(model: str) -> float:
    """The k from which the model's result counts as sharp."""
    return SHARP_K_BY_MODEL.get(model, SHARP_K)


def fast_area(w: int, h: int, spec: Spec) -> float:
    """Pixels the crop w × h gets at Fast."""
    base = float(spec.base_res) * spec.base_res
    return max(base, min(float(w) * h, EDIT_FAST_MP * 1e6)) if spec.edit else base


def area(w: int, h: int, spec: Spec, level: float) -> float:
    """Pixels at `level` (a scale from 1 to 4): Fast's area times the scale, the crop's own size and the cap as the
    ceiling of the raise; a ceiling below Fast keeps Fast (Fast is what the function sends today)."""
    fast = fast_area(w, h, spec)
    top = float(w) * h
    if spec.cap_mp:
        top = min(top, float(spec.cap_mp) * 1e6)
    return max(fast, min(fast * float(level), top))


def size(w: int, h: int, spec: Spec, level: float) -> tuple[int, int]:
    """The generation size for a crop w × h, the same rounding as before (imaging.gen_size)."""
    return imaging.gen_size(w, h, math.sqrt(area(w, h, spec, level)), multiple=spec.multiple)


def k_of(gen: tuple[int, int], crop_wh: tuple[int, int]) -> float:
    """Linear factor: the model's width over the crop's (the crop is scaled evenly, the selection gets the same)."""
    return gen[0] / float(max(1, crop_wh[0]))


def grade(k: float, model: str) -> Grade:
    """The word for a k."""
    if k >= sharp_k(model):
        return Grade.SHARP
    return Grade.SLIGHTLY_SOFT if k >= SOFT_K_BY_MODEL.get(model, SOFT_K) else Grade.SOFT


def pick(w: int, h: int, spec: Spec, model: str, top: Level = Level.QUALITY) -> Level:
    """The smallest level at which the selection comes back sharp; `top` when none does (a lower `top` is the highest
    level that ran on this GPU)."""
    for lv in Level:
        if lv >= top:
            return top
        if grade(k_of(size(w, h, spec, lv), (w, h)), model) is Grade.SHARP:
            return lv
    return top


def pick_scale(w: int, h: int, spec: Spec, model: str, top: float = SCALE_MAX) -> float:
    """Auto: the smallest scale at which the selection comes back sharp (k from sharp_k on), `top` when none does."""
    top = as_scale(top)
    fast = fast_area(w, h, spec)
    want = sharp_k(model) ** 2 * float(w) * h  # k is linear: the area grows with its square
    s = min(top, max(SCALE_MIN, math.ceil(want / fast * 100) / 100))
    while s < top and grade(k_of(size(w, h, spec, s), (w, h)), model) is not Grade.SHARP:
        s = min(top, round(s + 0.05, 2))  # the size's rounding to the graph's step can land just below
    return s


def search_scale(size_of, crop_wh: tuple[int, int], model: str, top: float = SCALE_MAX, step: float = 0.05) -> float:
    """Auto for a size rule of its own (Fill "Add something new", way K): the smallest scale in steps of `step` whose
    size `size_of(scale)` comes back sharp, `top` when none does."""
    top = as_scale(top)
    s = SCALE_MIN
    while s < top:
        if grade(k_of(size_of(s), crop_wh), model) is Grade.SHARP:
            return s
        s = round(s + step, 2)
    return top


def k_cap(scale: float, low: float, high: float) -> float:
    """Way K's megapixel cap for a slider scale: `low` at the left end, `high` at the right end, in a straight line."""
    t = (as_scale(scale) - SCALE_MIN) / (SCALE_MAX - SCALE_MIN)
    return low + t * (high - low)


def as_scale(v) -> float:
    """A saved value (a scale, or an old Level 1, 2, 4) as a scale from 1 to 4; anything else is Fast."""
    try:
        s = float(v)
    except (TypeError, ValueError):
        return SCALE_MIN
    if math.isnan(s):
        return SCALE_MIN
    return min(SCALE_MAX, max(SCALE_MIN, round(s, 2)))


def crop(bounds: "tuple[int, int, int, int] | None", canvas: tuple[int, int], context: float, grow: bool) -> tuple:
    """The crop's size for a PhotoCraft selection [x, y, w, h] as Bridge._plan builds it: Fill and Remove grow the box
    by Context (`grow`); without `grow` the box itself (the window passes no bounds for Edit, which sends the whole
    picture); no selection = the whole picture."""
    cw, ch = canvas
    if not bounds:
        return cw, ch
    x, y, w, h = (int(round(v)) for v in bounds)
    x, y = max(0, x), max(0, y)
    box = imaging.Box(x, y, max(1, min(w, cw - x)), max(1, min(h, ch - y)))
    if grow:
        box = imaging.grow_box(box, canvas, context)
    return box.w, box.h


def level_from_native(edit: bool, native: bool, native_mp: float) -> Level:
    """A page saved before the slider: "Original size" on becomes Balanced once (Fill, Remove), in Edit only when it was
    raised above Edit's Fast (the start value 2 MP is Fast)."""
    if not native:
        return Level.FAST
    if edit:
        return Level.BALANCED if float(native_mp) > EDIT_FAST_MP else Level.FAST
    return Level.BALANCED


def forget_native(saved: dict) -> None:
    """Takes the old "original size" tick out of a page's saved settings: without a `res_level` beside it the tick would
    set the slider again at the next load (level_from_native), and the slider's page has no tick to remove it with."""
    saved.pop("native", None)
    saved.pop("native_mp", None)


def as_level(v) -> Level:
    """A saved value as a level; anything else is Fast."""
    try:
        return Level(int(v))
    except (TypeError, ValueError):
        return Level.FAST


def gen_mp(chosen: float, level: int, crop_wh: tuple[int, int], cap_mp: "float | None" = None) -> float:
    """MiniMax Edit draws a chosen area (megapixels of 1024²): the level multiplies it, never above the crop or the
    cap, never below the chosen area."""
    if float(level) <= Level.FAST:
        return chosen
    top = min(float(crop_wh[0]) * crop_wh[1], (cap_mp or math.inf) * 1e6) / 1048576
    return max(chosen, min(chosen * float(level), top))


def selection_of(doc) -> "tuple[tuple[int, int, int, int] | None, tuple[int, int]] | None":
    """(selection bounds [x, y, w, h] or None, picture size) from PhotoCraft's document.inspect; None without a picture.
    The bounds of a lasso are its enclosing rectangle."""
    if not isinstance(doc, dict):
        return None
    try:
        size_wh = (int(doc["width"]), int(doc["height"]))
    except (KeyError, TypeError, ValueError):
        return None
    if size_wh[0] <= 0 or size_wh[1] <= 0:
        return None
    b = doc.get("selectionBounds") if doc.get("hasSelection", True) else None
    try:
        bounds = tuple(int(round(float(v))) for v in b) if b else None
    except (TypeError, ValueError):
        bounds = None
    if bounds is not None and (len(bounds) != 4 or bounds[2] <= 0 or bounds[3] <= 0):
        bounds = None
    return bounds, size_wh
