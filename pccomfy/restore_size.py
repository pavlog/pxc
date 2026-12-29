"""The sizes of Ideogram 4.6 Upscale (workflows/ideogram46-upscale.json, docs/plan/ideogram-upscale.md).

The restore LoRA sees the picture as a reference of about 1 megapixel and paints it anew at the size of the result. The
VAE and the model cut or pad every other size, which moves the content by up to 18 px. So the reference is always a
multiple of 32 in the shape of what is painted, a result from TILES_FROM_MP on is painted in tiles of a multiple of 128,
one below PAINT_FROM_MP is painted larger and scaled down, and the scheduler gets the size of the input.
The nodes the sizes go into carry `pc_role` in their _meta.
"""

from __future__ import annotations

import math

TILES_FROM_MP = 4.0
PAINT_FROM_MP = 1.5  # painted at 0.4 MP the result is not sharp, at 1.5 MP it is
PAINT_SHAPE = 0.02  # scaling to the result takes this much back; the reference has to fit exactly
TILE, OVERLAP = 2048, 128  # about 4 MP a tile, the size the LoRA was trained for
REF_AREA = 1024 * 1024
REF_RANGES = ((0.8, 1.25), (0.5, 1.5))  # the second one only when no size of the first keeps the shape
SHAPE_OK = 0.0005  # the reference's shape is this close: less than 2 px on a tile
SCHEDULER_MIN = 256  # what Ideogram4Scheduler accepts


def _nearest(value: float, multiple: int) -> int:
    return max(multiple, round(value / multiple) * multiple)


def tile_side(total: int) -> int:
    """Equal tiles of about TILE px at most, a multiple of 128."""
    n = max(1, math.ceil((total - OVERLAP) / TILE))
    return math.ceil(((total - OVERLAP) / n + OVERLAP) / 128) * 128


def ref_size(w: int, h: int) -> tuple[int, int]:
    """The reference for a painted area of w x h: about 1 MP, multiples of 32, the shape as close as possible."""

    def error(size: tuple[int, int]) -> float:
        return round(abs(math.log(size[0] * h / (size[1] * w))), 4)

    best = (w, h)
    for low, high in REF_RANGES:
        sides = range(32, 8193, 32)
        sizes = [
            (a, b)
            for a in sides
            for b in (_nearest(a * h / w, 32), _nearest(a * h / w - 16, 32), _nearest(a * h / w + 16, 32))
            if low * REF_AREA <= a * b <= high * REF_AREA
        ]
        if sizes:
            best = min(sizes, key=lambda s: (error(s), abs(s[0] * s[1] - REF_AREA)))
            if error(best) <= SHAPE_OK:
                break
    return best


def paint_size(w: int, h: int) -> tuple[int, int]:
    """What is painted for a small result of w x h: PAINT_FROM_MP or a little more, in a size the reference fits."""
    area = PAINT_FROM_MP * 1e6
    sizes = []
    for a in range(32, 8193, 32):
        b = _nearest(a * h / w, 32)
        if area <= a * b <= 1.25 * area and abs(math.log(a * h / (b * w))) <= PAINT_SHAPE:
            sizes.append((a, b))
    if not sizes:
        grow = math.sqrt(area / (w * h))
        return _nearest(w * grow, 32), _nearest(h * grow, 32)

    def misfit(size: tuple[int, int]) -> tuple[bool, float]:
        ref = ref_size(*size)
        return abs(math.log(ref[0] * size[1] / (ref[1] * size[0]))) > SHAPE_OK, size[0] * size[1]

    return min(sizes, key=misfit)


def plan(w: int, h: int, factor: float) -> dict[str, tuple[int, int]]:
    """The sizes for a picture of w x h: `result` (what is opened), `work` (what is painted), `tile` (what the model
    paints at once, the same as `work` without tiles), `ref` and `scheduler`."""
    result = (max(1, round(w * factor)), max(1, round(h * factor)))
    if result[0] * result[1] >= TILES_FROM_MP * 1e6:
        tile = (tile_side(result[0]), tile_side(result[1]))
        work = (max(result[0], tile[0]), max(result[1], tile[1]))  # a side with one tile only grows to that tile
    elif result[0] * result[1] < PAINT_FROM_MP * 1e6:
        tile = work = paint_size(*result)
        factor *= math.sqrt(work[0] * work[1] / (result[0] * result[1]))
    else:
        tile = work = (_nearest(result[0], 32), _nearest(result[1], 32))
    scheduler = tuple(max(SCHEDULER_MIN, _nearest(side / factor, 16)) for side in tile)
    return {"result": result, "work": work, "tile": tile, "ref": ref_size(*tile), "scheduler": scheduler}


def _roles(graph: dict) -> dict[str, str]:
    return {
        str(n["_meta"]["pc_role"]): nid
        for nid, n in graph.items()
        if isinstance(n, dict) and n.get("_meta", {}).get("pc_role")
    }


def fit(graph: dict, width: int, height: int, factor: float) -> None:
    """The sizes into the graph, in place; without tiles the tile nodes are left out, and the last scaling when the
    painted size is the result's. A graph without the roles stays as it is."""
    role = _roles(graph)
    if "tiles" not in role:
        return
    sizes = plan(width, height, factor)

    def put(name: str, size: tuple[int, int], keys: tuple[str, str] = ("width", "height")) -> None:
        graph[role[name]]["inputs"].update(zip(keys, size))

    put("enlarge", sizes["work"])
    put("tiles", sizes["tile"], ("tile_width", "tile_height"))
    put("merge", sizes["work"], ("final_width", "final_height"))
    put("latent", sizes["tile"])
    put("reference", sizes["ref"])
    put("scheduler", sizes["scheduler"])
    put("result", sizes["result"])
    painted = graph[role["colors"]]["inputs"]["image_target"]
    last = graph[role["result"]]["inputs"]
    if sizes["tile"] == sizes["work"]:
        graph[role["reference"]]["inputs"]["image"] = graph[role["enlarge"]]["inputs"]["image"]
        last["image"] = painted
        for name in ("enlarge", "tiles", "merge", "colors"):
            del graph[role[name]]
    if sizes["work"] == sizes["result"]:
        for node in graph.values():
            for key, link in node["inputs"].items():
                if link == [role["result"], 0]:
                    node["inputs"][key] = last["image"]
        del graph[role["result"]]
