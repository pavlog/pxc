"""Kandinsky ImageSR 2.0 (docs/plan/kandinsky-sr.md): an upscaler of its own, no prompt, no seed.

It runs on ComfyUI's own nodes (0.50 or newer): the picture is enlarged (bicubic), cut into tiles, every tile gets one step,
the tiles are blended. This file holds what is special about it: the model files, the factors, Creativity and the sizes that
go into workflows/kandinsky-imagesr-upscale.json. The nodes the sizes go into carry `pc_role` in their _meta.

Plain data and small helpers (no Tk, no import of manifest: that one reads this file).
"""

from __future__ import annotations

KEY = "kandinsky"
LABEL = "Kandinsky ImageSR"  # without "2.0": with it the name is wider than the model chip

SCHEDULER, NO_PROMPT = "KandinskyImageSRScheduler", "ConditioningEmpty"  # the two nodes that came with ComfyUI 0.50
NODES = (SCHEDULER, NO_PROMPT)
NEEDS = ("ComfyUI itself (Kandinsky nodes, 0.50 or newer): update ComfyUI", "https://github.com/comfyanonymous/ComfyUI")

INT8 = "Kandinsky-ImageSR-2.0-INT8-ConvRot.safetensors"
W4A8 = "Kandinsky-ImageSR-2.0-W4A8-ConvRot.safetensors"
# To switch: this one line and the workflow's file name, then tools/update_readme_downloads.py.
STANDARD = W4A8
OTHER = W4A8 if STANDARD == INT8 else INT8  # counts as the standard file when that one is missing (variants.py)
VAE = "ae.safetensors"  # the FLUX.1 VAE, the file Z-Image uses too

SCALES = (1.5, 2.0, 3.0, 4.0)  # Refine Image runs at 1x (bridge.SCALE_MODES)
SCALE_START = 2.0
CREATIVITY_MIN, CREATIVITY_MAX, CREATIVITY_START = 0, 8, 8
MIX_START = 0.7  # Upscale: 0.8 made wrinkles too deep, 0.65 let the noise of the source through (blind test, 2x)

TILE = 1024  # the tile size the model was made for; the overlap of 256 is in the workflow
MULTIPLE = 16  # the VAE cuts a side that is no multiple of 8, the model works in pairs of its pixels
SMALLEST = 64  # what the tile nodes accept


def scale_error() -> str:
    return f"{LABEL} enlarges by {' or '.join(f'{s:g}x' for s in SCALES)} only."


def clamp_creativity(value) -> int:
    try:
        return min(CREATIVITY_MAX, max(CREATIVITY_MIN, round(float(value))))
    except (TypeError, ValueError):
        return CREATIVITY_START


def in_graph(graph: dict) -> bool:
    return any(isinstance(n, dict) and n.get("class_type") == SCHEDULER for n in (graph or {}).values())


def work_side(side: int) -> int:
    """The side that is painted for a side of the result: from one tile on the same, a smaller one the nearest multiple."""
    return side if side >= TILE else max(SMALLEST, round(side / MULTIPLE) * MULTIPLE)


def fit(graph: dict, width: int, height: int, extra: dict) -> None:
    """The run's factor, Creativity and sizes into the graph, in place, for a picture of width x height. A result with a
    side below one tile may be painted a few pixels off; only then the last scaling stays in the graph."""
    factor = float(extra.get("scale", 1.0))
    result = (max(1, round(width * factor)), max(1, round(height * factor)))
    work = (work_side(result[0]), work_side(result[1]))
    role = {n["_meta"]["pc_role"]: nid for nid, n in graph.items() if n.get("_meta", {}).get("pc_role")}

    def put(name: str, size: tuple[int, int], keys: tuple[str, str] = ("width", "height")) -> None:
        graph[role[name]]["inputs"].update(zip(keys, size))

    put("enlarge", work)
    put("merge", work, ("final_width", "final_height"))
    put("result", result)
    graph[role["scheduler"]]["inputs"].update(
        scale=factor, creativity=clamp_creativity(extra.get("creativity", CREATIVITY_START))
    )
    if work == result:
        for node in graph.values():
            for key, link in node["inputs"].items():
                if link == [role["result"], 0]:
                    node["inputs"][key] = [role["merge"], 0]
        del graph[role["result"]]
