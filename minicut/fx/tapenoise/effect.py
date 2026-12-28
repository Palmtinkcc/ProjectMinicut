"""Tape noise: white horizontal dropout dashes and dark specks."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "tapenoise"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    seed_i = (int(p["seed"]) * 7919 + int(c.lt * 24.0) * 104729) & 0xFFFFFFFF
    r = np.random.default_rng(seed_i)
    x0s, y0s, x1s, y1s, vs = [], [], [], [], []
    for _ in range(int(2 + a * 40)):
        y = int(r.integers(0, h))
        x0 = int(r.integers(0, w))
        ln = int(w * r.uniform(0.02, 0.25))
        x1 = min(w, x0 + ln)
        th = max(1, int(max(1.0, float(r.integers(1, 3)) * c.k)))
        v = float(r.integers(140, 256)) / 255.0
        x0s.append(x0); y0s.append(y); x1s.append(x1); y1s.append(min(h, y + th)); vs.append(v)
    n = len(x0s)
    pad = 42 - n
    return Built([Pass(SH["main"], {
        "u_a": a,
        "u_n": n,
        "u_x0": tuple(x0s) + (0,) * pad,
        "u_y0": tuple(y0s) + (0,) * pad,
        "u_x1": tuple(x1s) + (0,) * pad,
        "u_y1": tuple(y1s) + (0,) * pad,
        "u_v": tuple(vs) + (0.0,) * pad,
        "u_seed": seed_i & 0x7FFFFFFF,
    })])
