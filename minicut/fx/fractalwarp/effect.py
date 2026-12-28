"""Fractal warp: multi-layer FBM domain distortion."""
from ..pool.gl import Pass, Built, shaders

ID = "fractalwarp"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"]) * c.k
    it = int(p["iterations"])
    if abs(amt) < 1e-4 or it < 1:
        return Built([])
    return Built([Pass(SH["main"], {
        "u_amt": amt,
        "u_s": max(1.0, float(p["size"]) * c.k),
        "u_t": c.lt * float(p["speed"]),
        "u_it": it,
        "u_seed": int(p["seed"]),
    })])
