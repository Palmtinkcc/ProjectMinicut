"""Streak strips: horizontal speed-line strips blurred by random horizontal lengths."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "streakstrips"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    r = np.random.default_rng(int(p["seed"]) + int(c.lt * float(p["rate"])))
    n = int(p["strips"])
    cuts = np.linspace(0, h, n + 1).astype(int)
    ends, lens = [], []
    dens = float(p["density"]) / 100.0
    for i in range(n):
        L = int(max(0.0, float(r.uniform(0.2, 1.0)) * float(p["length"]) * c.k))
        use = (L > 1) and (float(r.random()) < dens)
        ends.append(int(cuts[i + 1]))
        lens.append(min(255, L) if use else 0)
    if not any(lens):
        return Built([])
    pad = 80 - n
    u = {"u_n": n, "u_end": tuple(ends) + (h,) * pad, "u_len": tuple(lens) + (0,) * pad}
    if opaque:
        return Built([Pass(SH["blur"], u)])
    from ...render.glfx_lib import _PREM, _UNPREM
    return Built([
        Pass(_PREM, {}, {"u_in": "in"}, "sspm", dt="f2"),
        Pass(SH["blur"], u, {"u_in": "sspm"}, "ssbl", dt="f2"),
        Pass(_UNPREM, {}, {"u_in": "ssbl"}, "main"),
    ], alpha=True)
