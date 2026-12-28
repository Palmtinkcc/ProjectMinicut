"""Noise line: thin horizontal static lines flashing across the picture."""
import numpy as np
from ..pool.gl import Pass, Built, bgr, shaders

ID = "noiseline"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    seed_i = (int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0xFFFFFFFF
    r = np.random.default_rng(seed_i)
    x0s, y0s, x1s, y1s = [], [], [], []
    for _ in range(int(2 + a * 60)):
        y = int(r.integers(0, h))
        th = max(1, int(max(1.0, float(r.integers(1, 3)) * c.k)))
        x0 = int(r.integers(0, w))
        ln = int(w * r.uniform(0.05, 0.6) * (0.4 + a))
        x1 = min(w, x0 + ln)
        x0s.append(x0); y0s.append(y); x1s.append(x1); y1s.append(min(h, y + th))
    n = len(x0s)
    pad = 62 - n
    return Built([Pass(SH["main"], {
        "u_n": n,
        "u_tint": 1 if p["tinted"] else 0,
        "u_col": bgr(p["color"]),
        "u_x0": tuple(x0s) + (0,) * pad,
        "u_y0": tuple(y0s) + (0,) * pad,
        "u_x1": tuple(x1s) + (0,) * pad,
        "u_y1": tuple(y1s) + (0,) * pad,
        "u_seed": seed_i & 0x7FFFFFFF,
    })])
