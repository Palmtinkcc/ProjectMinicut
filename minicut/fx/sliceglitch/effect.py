"""Slice glitch: horizontal or vertical slices displaced by random shifts."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "sliceglitch"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0xFFFFFFFF)
    n_cuts = int(p["slices"])
    vert = p["direction"] == "vertical"
    hh, ww = (w, h) if vert else (h, w)
    cuts = np.sort(r.integers(0, hh, n_cuts))
    ends, shs = [], []
    prev = 0
    for ct in list(cuts) + [hh]:
        ct = int(ct)
        s_val = float(r.normal(0, ww * 0.1 * a)) if r.random() < 0.3 + 0.6 * a else 0.0
        if ct > prev:
            ends.append(ct)
            shs.append(s_val)
            prev = ct
    n = len(ends)
    pad = 61 - n
    return Built([Pass(SH["main"], {
        "u_n": n,
        "u_vert": 1 if vert else 0,
        "u_end": tuple(ends) + (hh,) * pad,
        "u_sh": tuple(shs) + (0.0,) * pad,
    })])
