"""Radial repeat: copies placed around a spinning ring."""
import math
from ..pool.gl import Built, xform, repeat_quads_passes

ID = "repradial"


def build(p, c, w, h, opaque):
    n = int(p["count"])
    R = float(p["radius"]) * c.k
    sz = float(p["size"]) / 100.0
    turn = float(p["turn"]) / 100.0
    base_a = math.radians(float(p["start"]) + c.lt * float(p["spin"]))
    items = []
    for i in range(n):
        a = 2.0 * math.pi * i / n + base_a
        items.append((xform(w, h, math.cos(a) * R, math.sin(a) * R, math.degrees(a) * turn, sz), 1.0))
    return Built(repeat_quads_passes(items), alpha=True)
