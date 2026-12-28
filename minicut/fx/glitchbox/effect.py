"""Glitch box: random rectangular shifts, inversions and channel swaps."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "glitchbox"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0xFFFFFFFF)
    n = int(1 + a * 16)
    x0s, y0s, x1s, y1s, ks, dxs = [], [], [], [], [], []
    for _ in range(n):
        bw = int(w * r.uniform(0.05, 0.4))
        bh = int(h * r.uniform(0.02, 0.22))
        x0 = int(r.integers(0, max(1, w - bw)))
        y0 = int(r.integers(0, max(1, h - bh)))
        k = int(r.integers(0, 4))
        dx = int(r.normal(0, w * 0.1 * a))
        x0s.append(x0); y0s.append(y0); x1s.append(x0 + bw); y1s.append(y0 + bh); ks.append(k); dxs.append(dx)
    pad = 17 - n
    return Built([Pass(SH["main"], {
        "u_n": n,
        "u_x0": tuple(x0s) + (0,) * pad,
        "u_y0": tuple(y0s) + (0,) * pad,
        "u_x1": tuple(x1s) + (0,) * pad,
        "u_y1": tuple(y1s) + (0,) * pad,
        "u_k": tuple(ks) + (0,) * pad,
        "u_dx": tuple(dxs) + (0,) * pad,
    })])
