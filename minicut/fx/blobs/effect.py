"""Color blobs: metaball lava-lamp field at half resolution with soft alpha."""
import math
import numpy as np
from ..pool.gl import Pass, Built, bgr, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "blobs"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    r = np.random.default_rng(int(p["seed"]))
    n = int(p["count"])
    t = c.lt * float(p["speed"])
    R = max(1.0, float(p["scale"]) * c.k) * 2.0
    bx, by, br2 = [], [], []
    for _ in range(n):
        ph = r.random(4) * 6.28
        sp = float(r.uniform(0.4, 1.2))
        bx.append(w * (0.5 + 0.38 * math.sin(t * sp + float(ph[0]))))
        by.append(h * (0.5 + 0.38 * math.sin(t * sp * 0.8 + float(ph[1]))))
        rad = R * float(r.uniform(0.7, 1.3))
        br2.append(rad * rad)
    pad = 20 - n
    ww, hh = (w + 1) // 2, (h + 1) // 2
    mode = p["mode"]
    return Built([
        Pass(SH["field"], {
            "u_n": n,
            "u_bx": tuple(bx) + (0.0,) * pad,
            "u_by": tuple(by) + (0.0,) * pad,
            "u_br2": tuple(br2) + (0.0,) * pad,
            "u_c1": bgr(p["c1"]), "u_c2": bgr(p["c2"]), "u_c3": bgr(p["c3"]),
        }, {}, "bl0", size=(ww, hh), dt="f2"),
        Pass(SH["fin"], {"u_mode": BLEND_MODES.get(mode, 2), "u_op": op}, {"u_in": "in", "u_fld": "bl0"}, "main"),
    ], alpha=(mode in ALPHA_BLEND_MODES))
