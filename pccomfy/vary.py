"""Vary Image: a variant of the open picture (docs/plan/vary.md). Text to image from the picture
(Bridge.starts_from_image) with a description of it as the prompt; an empty prompt field lets a text model write that
description."""

from __future__ import annotations

import re
from dataclasses import dataclass

from . import imaging
from .enums import StrEnum


class Strength(StrEnum):
    """The two buttons of Vary Image; models.Mode.vary holds the denoise of each."""

    SUBTLE = "subtle"
    STRONG = "strong"


# the question of the rated rounds 2 and 3: another wording needs a round of its own
QUESTION = (
    "Write an image prompt that would recreate this picture, in two or three sentences and at most 80 words. Name the "
    "kind of picture (photo, painting, drawing ...), every main person, animal or object with its place in the frame, "
    "pose, expression, hair and clothing, then the setting, the light and the colors. "
    "If there is text in the picture, quote it exactly and say where it stands. Name only what is there, never what is "
    "missing. No preamble."
)


MIN_MP = 1.0  # of 1024 x 1024: Qwen draws broken people at 384x256 (probe A12, docs/plan/vary.md)


def drawn_size(w: int, h: int, cap_mp: float, multiple: int) -> tuple[int, int]:
    """The size the model draws a variation at: the picture's own, a small one at MIN_MP (scaled back afterwards)."""
    if w * h < MIN_MP * 1024 * 1024:
        return imaging.area_size(w, h, MIN_MP, multiple=multiple)
    return imaging.canvas_size(w, h, cap_mp, multiple=multiple)


@dataclass
class VaryWay:
    """What a Vary run carries beside the prompt (one group of bridge.Request)."""

    on: bool = False
    writer: str = ""  # the text model file (as ComfyUI lists it) that describes the picture
    doc: str = ""  # the name of the document the picture comes from
    written_for: str = ""  # picture_key of the picture PxC wrote the prompt for; "" = the user's own text


def picture_key(doc: str, size) -> str:
    """Which open picture a description belongs to. The document, not its pixels: every result is a new layer on top."""
    return f"{doc}|{int(size[0])}x{int(size[1])}"


def needs_description(way: VaryWay, prompt: str, size) -> bool:
    """An empty field, or PxC's own unedited text about another picture."""
    if not prompt.strip():
        return True
    return bool(way.written_for) and way.written_for != picture_key(way.doc, size)


def without_negations(text: str) -> str:
    """The description without sentences on what is not there ("No text visible."): an image model may draw it."""
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    return " ".join(x for x in sentences if not re.match(r"(no|there (is|are) no)\b", x, re.IGNORECASE))
