"""Ripple water: spreading concentric rain-on-water rings with light/dark shading."""
import math
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "ripplewater"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    n = int(p["drops"])
    spd = float(p["speed"])
    L = max(1.0, float(p["length"]) * c.k)
    pxs, pys, rads, decs = [], [], [], []
    for i in range(n):
        r = np.random.default_rng(int(p["seed"]) * 37 + i)
        per = float(r.uniform(1.5, 3.0)) / max(spd, 0.05)
        ph = (c.lt + float(r.random()) * per) % per
        pxs.append(float(r.random()) * w)
        pys.append(float(r.random()) * h)
        rads.append(ph * min(w, h) * 0.35 * spd)
        decs.append(math.exp(-ph / per * 2.5))
    pad = 12 - n
    return Built([Pass(SH["main"], {
        "u_n": n,
        "u_L": L,
        "u_amt": float(p["amount"]) * c.k,
        "u_sh": 0.35 * float(p["shade"]) / 100.0,
        "u_px": tuple(pxs) + (0.0,) * pad,
        "u_py": tuple(pys) + (0.0,) * pad,
        "u_rad": tuple(rads) + (0.0,) * pad,
        "u_dec": tuple(decs) + (0.0,) * pad,
    })])
