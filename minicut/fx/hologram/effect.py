"""Hologram: jittered horizontal slices, edge glow, rolling scanlines and flicker."""
import math
import numpy as np
from ..pool.gl import Pass, Built, edges_passes, bgr, shaders

ID = "hologram"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * 20.0) * 104729) & 0xFFFFFFFF)
    y = np.arange(h, dtype=np.float32)
    jit = (np.sin(y * 0.15 + c.lt * 9.0) * 0.5 + r.normal(0, 0.5, h)) * (float(p["jitter"]) / 100.0) * w * 0.02
    fl_rnd = float(r.random())
    fl = 1.0 - (float(p["flicker"]) / 100.0) * (0.5 + 0.5 * math.sin(c.lt * 47.0) * fl_rnd)
    if h > 512:
        return None
    ps = [Pass(SH["shift"], {"u_sh": tuple(jit.astype(np.float32).tolist()) + (0.0,) * (512 - h)}, {"u_in": "in"}, "hg0")]
    ps.extend(edges_passes(w, h, 1.5, c.k, src="hg0", prefix="hge", out="hge"))
    ps.append(Pass(SH["fin"], {
        "u_col": bgr(p["color"]),
        "u_sp": max(1.0, float(p["lines"]) * c.k),
        "u_roll": c.lt * float(p["roll"]),
        "u_glow": float(p["glow"]) / 100.0,
        "u_op": op * fl,
    }, {"u_in": "hg0", "u_edges": "hge"}, "main"))
    return Built(ps, alpha=True)
