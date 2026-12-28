"""Noise glitch: bursts of digital noise inside random horizontal strips."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "noiseglitch"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    seed_i = (int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0xFFFFFFFF
    r = np.random.default_rng(seed_i)
    x0s, y0s, x1s, y1s = [], [], [], []
    for _ in range(int(1 + a * 10)):
        bw = int(w * r.uniform(0.1, 0.6))
        bh = int(h * r.uniform(0.01, 0.12))
        x0 = int(r.integers(0, max(1, w - bw)))
        y0 = int(r.integers(0, max(1, h - bh)))
        x0s.append(x0); y0s.append(y0); x1s.append(x0 + bw); y1s.append(y0 + bh)
    n = len(x0s)
    pad = 11 - n
    return Built([Pass(SH["main"], {
        "u_k": a * 0.6,
        "u_mono": 1 if p["mono"] else 0,
        "u_n": n,
        "u_x0": tuple(x0s) + (0,) * pad,
        "u_y0": tuple(y0s) + (0,) * pad,
        "u_x1": tuple(x1s) + (0,) * pad,
        "u_y1": tuple(y1s) + (0,) * pad,
        "u_seed": seed_i & 0x7FFFFFFF,
    })])
