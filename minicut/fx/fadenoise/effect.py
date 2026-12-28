"""Fade noise: grain-by-grain alpha wipe with optional horizontal sweep."""
from ..pool.gl import Pass, Built, prog, shaders

ID = "fadenoise"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    return Built([Pass(SH["main"], {
        "u_pr": pr,
        "u_s": max(1.0, float(p["grain"]) * c.k),
        "u_sw": float(p["sweep"]) / 100.0,
        "u_seed": int(p["seed"]),
    })], alpha=True)
