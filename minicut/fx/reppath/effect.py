"""Repeat along path: copies placed along a wave, circle or spiral."""
import math
from ..pool.gl import Built, xform, repeat_quads_passes

ID = "reppath"


def build(p, c, w, h, opaque):
    n = int(p["count"])
    sz = float(p["size"]) / 100.0
    turn = float(p["turn"]) / 100.0
    spd = c.lt * float(p["speed"]) * 0.1
    loop = bool(p["loop"])
    path = p["path"]
    items = []
    for i in range(n):
        u = i / max(1, n - 1) + spd
        if loop:
            u -= math.floor(u)
        if path == "wave":
            px = (u - 0.5) * w * 0.9
            py = math.sin(u * 4.0 * math.pi) * h * 0.25
            rot = math.cos(u * 4.0 * math.pi) * 25.0
        elif path == "circle":
            px = math.cos(u * 2.0 * math.pi) * w * 0.3
            py = math.sin(u * 2.0 * math.pi) * h * 0.3
            rot = math.degrees(u * 2.0 * math.pi)
        else:
            rr = u * min(w, h) * 0.45
            px = math.cos(u * 6.0 * math.pi) * rr
            py = math.sin(u * 6.0 * math.pi) * rr
            rot = math.degrees(u * 6.0 * math.pi)
        items.append((xform(w, h, px, py, rot * turn, sz), 1.0))
    return Built(repeat_quads_passes(items), alpha=True)
