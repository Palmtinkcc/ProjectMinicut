"""Scatter repeat: copies placed at random positions, sizes, angles and drift."""
import math
import numpy as np
from ..pool.gl import Built, xform, repeat_quads_passes

ID = "repscatter"


def build(p, c, w, h, opaque):
    r = np.random.default_rng(int(p["seed"]))
    n = int(p["count"])
    t = c.lt * float(p["drift"])
    lo_s = min(float(p["min"]), float(p["max"]))
    hi_s = max(float(p["min"]), float(p["max"]), 1e-3)
    spr = float(p["spread"]) / 50.0
    rot_s = float(p["rot"])
    items = []
    for _ in range(n):
        ph = r.random(3) * 6.28
        sc = float(r.uniform(lo_s, hi_s)) / 100.0
        tx = float(r.uniform(-0.5, 0.5)) * w * spr + math.sin(t + float(ph[0])) * w * 0.02
        ty = float(r.uniform(-0.5, 0.5)) * h * spr + math.cos(t + float(ph[1])) * h * 0.02
        rot = float(r.normal(0, rot_s))
        items.append((xform(w, h, tx, ty, rot, sc), 1.0))
    return Built(repeat_quads_passes(items), alpha=True)
