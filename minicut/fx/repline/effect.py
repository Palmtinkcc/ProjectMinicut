"""Line repeat: copies arrayed along a line with progressive shrink and fade."""
import math
from ..pool.gl import Built, xform, repeat_quads_passes

ID = "repline"


def build(p, c, w, h, opaque):
    n = int(p["count"])
    ang = math.radians(float(p["angle"]))
    step = float(p["distance"]) * c.k
    ctr = float(p["center"])
    sz = float(p["size"]) / 100.0
    shk = float(p["shrink"]) / 100.0
    fd = float(p["fade"]) / 100.0
    items = []
    for i in range(n - 1, -1, -1):
        u = i / max(1, n - 1)
        sc = sz * (1.0 - shk * u)
        tx = math.cos(ang) * step * i - math.cos(ang) * step * (n - 1) * 0.5 * ctr
        ty = math.sin(ang) * step * i - math.sin(ang) * step * (n - 1) * 0.5 * ctr
        items.append((xform(w, h, tx, ty, 0.0, sc), 1.0 - fd * u))
    return Built(repeat_quads_passes(items), alpha=True)
