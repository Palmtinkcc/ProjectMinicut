"""Glitch: random horizontal band rolls + directional RGB split."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "glitch"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"]) / 100.0
    if amt <= 0.0:
        return Built([])
    rng = np.random.default_rng(int(c.lt * 12.0) * 7919 + int(p["seed"]))
    y0s, y1s, shs = [], [], []
    for _ in range(int(2 + amt * 14)):
        y0 = int(rng.integers(0, h))
        hh = int(rng.integers(max(1, h // 80), max(2, h // 8)))
        sh = int(rng.normal(0, w * 0.08 * amt))
        if hh > 0 and sh != 0:
            y0s.append(y0)
            y1s.append(min(h, y0 + hh))
            shs.append(sh)
    n = len(y0s)
    pad = 16 - n
    d = 6.0 * amt * c.k
    u_roll = {
        "u_n": n,
        "u_y0": tuple(y0s) + (0,) * pad,
        "u_y1": tuple(y1s) + (0,) * pad,
        "u_sh": tuple(shs) + (0,) * pad,
    }
    if d < 0.3:
        return Built([Pass(SH["roll"], u_roll)] if n > 0 else [])
    if n == 0:
        return Built([Pass(SH["split"], {"u_d": d})])
    return Built([
        Pass(SH["roll"], u_roll, {"u_in": "in"}, "gl0"),
        Pass(SH["split"], {"u_d": d}, {"u_in": "gl0"}, "main"),
    ])
