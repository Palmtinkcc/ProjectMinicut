"""Checkerboard wipe transition."""
from ..pool.gl import Pass, Built, prog, shaders

ID = "checkwipe"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    s = max(1.0, float(p["size"]) * c.k)
    return Built([Pass(SH["main"], {
        "u_pr": pr,
        "u_s": s,
        "u_nx": max(1.0, w / s),
        "u_sweep": 1 if p["sweep"] else 0,
    })], alpha=True)
