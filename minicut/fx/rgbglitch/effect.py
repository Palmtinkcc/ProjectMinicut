"""RGB glitch: B and R channels shifted sideways in independent horizontal bands."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "rgbglitch"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0xFFFFFFFF)
    data = {}
    for ci in (0, 2):
        ends, shs = [], []
        y = 0
        bias = w * 0.006 * a if ci == 0 else -w * 0.006 * a
        while y < h:
            hh = int(r.integers(max(1, h // 90), max(2, int(h * 0.12)) + 1))
            y1 = min(h, y + hh)
            ends.append(y1)
            shs.append(float(r.normal(0, w * 0.04 * a)) + bias)
            y = y1
        if len(ends) > 96:
            return None
        data[ci] = (ends, shs)
    eb, sb = data[0]
    er, sr = data[2]
    nb, nr = len(eb), len(er)
    return Built([Pass(SH["main"], {
        "u_nb": nb, "u_nr": nr,
        "u_eb": tuple(eb) + (h,) * (96 - nb),
        "u_sb": tuple(sb) + (0.0,) * (96 - nb),
        "u_er": tuple(er) + (h,) * (96 - nr),
        "u_sr": tuple(sr) + (0.0,) * (96 - nr),
    })])
