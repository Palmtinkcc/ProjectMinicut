"""Burning wipe transition with glowing fire edge."""
from ..pool.gl import Pass, Built, prog, shaders

ID = "burnwipe"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    return Built([Pass(SH["main"], {
        "u_s": max(1.0, float(p["scale"]) * c.k) * 2.0,
        "u_t": pr * 1.3 - 0.15,
        "u_ew": float(p["edge"]) / 100.0 * 0.12 + 1e-3,
        "u_seed": int(p["seed"]),
    })], alpha=True)
