"""Meteor: instanced shooting stars with glowing tails."""
import math
import numpy as np
from ..pool.gl import Built, disc_pass, particle_fin_passes, bgr

ID = "meteor"


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    col = np.array(bgr(p["color"]), np.float32)
    t = c.lt * float(p["speed"])
    a = math.radians(float(p["angle"]))
    dx, dy = math.cos(a), math.sin(a)
    n = int(p["count"])
    rows = []
    for i in range(n):
        r = np.random.default_rng(int(p["seed"]) * 51 + i)
        per = float(r.uniform(0.8, 2.2))
        ph = ((t + float(r.random()) * per) % per) / per
        L = max(1.0, float(p["length"]) * c.k) * float(r.uniform(0.6, 1.4))
        sx = float(r.uniform(-0.2, 1.2)) * w
        sy = float(r.uniform(-0.3, 0.6)) * h
        hx = sx + dx * (ph * (w + h) * 0.9)
        hy = sy + dy * (ph * (w + h) * 0.9)
        for k in range(12):
            f = 1.0 - k / 12.0
            qx = hx - dx * L * k / 12.0
            qy = hy - dy * L * k / 12.0
            rad = max(1.0, float(int(max(1.0, float(p["size"]) * 0.5 * c.k) * f)))
            rows.append([qx + 0.5, qy + 0.5, rad, 0.0, col[0] * f * f, col[1] * f * f, col[2] * f * f, 1.0])
    arr = np.array(rows, np.float32)
    ps = [disc_pass(arr, len(arr), out="mtcv")] + particle_fin_passes(w, h, c.k, "mtcv", 3.0, p["mode"], op, prefix="mtg")
    return Built(ps, alpha=(p["mode"] in ("behind", "replace", "add", "screen")))
