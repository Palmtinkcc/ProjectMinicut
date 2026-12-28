"""Star glow: twinkling 4-point cross + diagonal stars with Gaussian glow."""
import math
import numpy as np
from ..pool.gl import Built, line_pass, particle_fin_passes, bgr

ID = "starglow"


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    r = np.random.default_rng(int(p["seed"]))
    col = np.array(bgr(p["color"]), np.float32)
    t = c.lt * float(p["speed"])
    sz = max(1.0, float(p["size"]) * c.k)
    segs = []
    for _ in range(int(p["count"])):
        x = float(r.random()) * w
        y = float(r.random()) * h
        ph = float(r.random()) * 6.28
        tw = max(0.0, math.sin(t * 2.0 + ph))
        rad = sz * (0.5 + float(r.random())) * 2.5 * tw
        if rad > 1.0:
            c1 = col * tw
            c2 = col * (tw * 0.6)
            r2 = rad * 0.5 * 0.70710678
            segs.append([x - rad + 0.5, y + 0.5, x + rad + 0.5, y + 0.5, c1[0], c1[1], c1[2], 0.5])
            segs.append([x + 0.5, y - rad + 0.5, x + 0.5, y + rad + 0.5, c1[0], c1[1], c1[2], 0.5])
            segs.append([x - r2 + 0.5, y - r2 + 0.5, x + r2 + 0.5, y + r2 + 0.5, c2[0], c2[1], c2[2], 0.5])
            segs.append([x - r2 + 0.5, y + r2 + 0.5, x + r2 + 0.5, y - r2 + 0.5, c2[0], c2[1], c2[2], 0.5])
    if not segs:
        return Built([])
    arr = np.array(segs, np.float32)
    ps = [line_pass(arr, len(arr), out="sgcv", clear=(0.0, 0.0, 0.0, 0.0))]
    ps.extend(particle_fin_passes(w, h, c.k, "sgcv", 4.0, p["mode"], op, prefix="sgg"))
    return Built(ps, alpha=(p["mode"] in ("behind", "replace", "add", "screen")))
