"""Colour profiles (docs/plan/farbprofile.md): the models know only sRGB, a document may be Adobe RGB, Display P3 or
ProPhoto RGB. The picture goes to the model converted to sRGB, the result comes back into the document's profile before
it is compared with the original or placed.

A profile is handed on as its bytes, None = nothing to convert (sRGB, no profile, not an RGB one, a broken one). Never
rely on ``Image.info``: most Pillow operations lose it. Pillow only, no Tk."""

from __future__ import annotations

import functools
import io

import numpy as np
from PIL import Image, ImageCms

KEY = "icc_profile"
SAME_LEVELS = 3  # a profile that moves no colour by more than this is sRGB, whoever wrote it
_RGB_MODES = ("RGB", "RGBA", "P", "RGBX")
_PCS_MODES = {"RGB": _RGB_MODES, "GRAY": ("L", "LA"), "CMYK": ("CMYK",)}


def _log(text: str) -> None:
    print(f"[pccomfy] color profile: {text}", flush=True)


def _open(icc: bytes) -> ImageCms.ImageCmsProfile:
    return ImageCms.ImageCmsProfile(io.BytesIO(icc))


@functools.lru_cache(maxsize=1)
def _srgb() -> bytes:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def _transform(source: bytes, target: bytes, mode_in: str, mode_out: str) -> ImageCms.ImageCmsTransform:
    """Relative colorimetric with black point compensation, as PhotoCraft converts."""
    return ImageCms.buildTransform(
        _open(source),
        _open(target),
        mode_in,
        mode_out,
        ImageCms.Intent.RELATIVE_COLORIMETRIC,
        ImageCms.Flags.BLACKPOINTCOMPENSATION,
    )


def _convert(im: Image.Image, source: bytes, target: bytes, mode_out: str) -> Image.Image:
    out = _transform(source, target, im.mode, mode_out).apply(im)
    out.info.pop(
        KEY, None
    )  # Pillow tags it; its sRGB profile carries the time, an upload would never be the same twice
    return out


def _probe() -> Image.Image:
    """Every combination of nine levels, for a look at what a profile does."""
    v = np.linspace(0, 255, 9).round().astype(np.uint8)
    return Image.fromarray(np.stack(np.meshgrid(v, v, v), axis=-1).reshape(27, 27, 3))


@functools.lru_cache(maxsize=32)
def _wide(icc: bytes) -> bool:
    """True for an RGB profile that is not sRGB and works in both directions."""
    try:
        head = _open(icc).profile
        if head.xcolor_space.strip() != "RGB":
            return False
        name = str(head.profile_description or "").lower().replace("_", " ")
        if "srgb v4 icc" in name:  # its tables are made for the eye, the pixels are plain sRGB
            return False
        probe = _probe()
        there = _convert(probe, icc, _srgb(), "RGB")
        _convert(there, _srgb(), icc, "RGB")
        moved = np.abs(np.asarray(there, dtype=np.int16) - np.asarray(probe, dtype=np.int16)).max()
        return bool(moved > SAME_LEVELS)
    except (ImageCms.PyCMSError, OSError, ValueError, TypeError, AttributeError) as e:
        _log(f"not usable, the picture is taken as sRGB ({e})")
        return False


def needed(icc) -> "bytes | None":
    """`icc` when its pictures must be converted for the model, else None."""
    return icc if isinstance(icc, bytes) and icc and _wide(icc) else None


def of(im: "Image.Image | None") -> "bytes | None":
    """The profile the picture carries, when it must be converted for the model, else None."""
    if im is None or im.mode not in _RGB_MODES:
        return None
    return needed(im.info.get(KEY))


def _plain(im: Image.Image) -> Image.Image:
    """RGB or RGBA: the two modes that are converted."""
    if im.mode in ("RGB", "RGBA") and "transparency" not in im.info:
        return im
    return im.convert("RGBA" if "A" in im.getbands() or "transparency" in im.info else "RGB")


def to_model(im: Image.Image, icc: "bytes | None") -> Image.Image:
    """The document's picture as the model sees it (sRGB); without a profile the picture itself."""
    if not icc:
        return im
    im = _plain(im)
    return _convert(im, icc, _srgb(), im.mode)


def for_model(im: Image.Image) -> Image.Image:
    """A picture just exported from PhotoCraft as the model sees it."""
    return to_model(im, of(im))


def to_document(im: Image.Image, icc: "bytes | None") -> Image.Image:
    """The model's picture in the document's profile (its numbers, no tag); without a profile the picture itself."""
    if not icc:
        return im
    im = _plain(im)
    return _convert(im, _srgb(), icc, im.mode)


def tagged(im: Image.Image, icc: "bytes | None") -> Image.Image:
    """The picture with the document's profile, for a file; without a profile the picture itself."""
    if not icc:
        return im
    im = im.copy()
    im.info[KEY] = icc
    return im


def as_srgb(im: Image.Image) -> Image.Image:
    """A picture from a file or the clipboard, or one for the screen, in sRGB by the profile it carries. Gray and CMYK
    are converted too: this picture does not have to go back."""
    icc = im.info.get(KEY)
    if im.mode in _RGB_MODES:
        return to_model(im, needed(icc))
    if not isinstance(icc, bytes) or im.mode not in ("L", "CMYK"):
        return im
    try:
        if im.mode not in _PCS_MODES.get(_open(icc).profile.xcolor_space.strip(), ()):
            return im
        return _convert(im, icc, _srgb(), "RGB")
    except (ImageCms.PyCMSError, OSError, ValueError, TypeError, AttributeError) as e:
        _log(f"not usable, the picture is taken as it is ({e})")
        return im


def eight_bit(im: Image.Image) -> Image.Image:
    """A 16-bit gray picture in 8 bit. Pillow's own convert cuts everything above 255 off: a white picture."""
    if not im.mode.startswith("I;16"):
        return im
    out = Image.fromarray((np.asarray(im).astype(np.uint16) >> 8).astype(np.uint8))
    if KEY in im.info:
        out.info[KEY] = im.info[KEY]
    return out
