"""VCR glitch: bottom tracking tear, random torn bands, RGB roll, and static."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "vcr"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    seed_i = (int(p["seed"]) * 7919 + int(c.lt * 15.0) * 104729) & 0xFFFFFFFF
    r = np.random.default_rng(seed_i)
    y0 = int(h * (0.78 + 0.18 * float(r.random())))
    sh = np.zeros(h, np.float32)
    sh[y0:] = r.normal(0, w * 0.05 * a, h - y0)
    for _ in range(int(a * 4)):
        yy = int(r.integers(0, h))
        hh = int(r.integers(2, 10))
        sh[yy:yy + hh] += float(r.normal(0, w * 0.1 * a))
    if h > 512:
        return None
    sh_list = sh.tolist() + [0.0] * (512 - h)
    ps = [
        Pass(SH["shift"], {"u_sh": tuple(sh_list)}, {"u_in": "in"}, "vc0"),
        Pass(SH["fin"], {
            "u_a": a,
            "u_y0": y0,
            "u_rb": int(3.0 * c.k * a),
            "u_seed": seed_i & 0x7FFFFFFF,
        }, {"u_in": "vc0"}, "main"),
    ]
    return Built(ps)
