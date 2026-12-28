"""VHS noise: full-frame grain plus flashing horizontal static bands."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "vhsnoise"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    seed_i = (int(p["seed"]) * 7919 + int(c.lt * 30.0) * 104729) & 0xFFFFFFFF
    r = np.random.default_rng(seed_i)
    y0s, y1s = [], []
    for _ in range(int(1 + a * 4)):
        y0 = int(r.integers(0, h))
        hh = int(r.integers(2, max(3, h // 14)))
        y0s.append(y0)
        y1s.append(min(h, y0 + hh))
    n = len(y0s)
    pad = 5 - n
    return Built([Pass(SH["main"], {
        "u_a": a,
        "u_n": n,
        "u_y0": tuple(y0s) + (0,) * pad,
        "u_y1": tuple(y1s) + (0,) * pad,
        "u_seed": seed_i & 0x7FFFFFFF,
    })])
