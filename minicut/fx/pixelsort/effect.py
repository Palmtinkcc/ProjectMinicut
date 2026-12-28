"""Pixel sort: multi-pass segmented bitonic sort along rows or columns."""
from ..pool.gl import Built
from ..pool.sort import sort_band_passes

ID = "pixelsort"


def build(p, c, w, h, opaque):
    vert = p["direction"] == "vertical"
    M = w if vert else h
    return Built(sort_band_passes(
        "in", "main", w, h, 0, M,
        float(p["low"]) / 100.0, float(p["high"]) / 100.0,
        p["key"], bool(p["reverse"]), vert, prefix="pxs",
    ))
