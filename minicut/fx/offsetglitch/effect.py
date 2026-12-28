"""Offset glitch: horizontal tear bands shifted sideways."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "offsetglitch"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0xFFFFFFFF)
    ends, shs = [], []
    y = 0
    while y < h:
        hh = int(r.integers(max(1, h // 90), max(2, int(h * 0.18)) + 1))
        y1 = min(h, y + hh)
        s_val = float(r.normal(0, w * 0.12 * a)) if r.random() < 0.15 + 0.6 * a else 0.0
        ends.append(y1)
        shs.append(s_val)
        y = y1
    if len(ends) > 96:
        return None
    n = len(ends)
    pad = 96 - n
    return Built([Pass(SH["main"], {"u_n": n, "u_end": tuple(ends) + (h,) * pad, "u_sh": tuple(shs) + (0.0,) * pad})])
