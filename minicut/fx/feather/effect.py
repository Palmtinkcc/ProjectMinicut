"""Feather: fades rectangle or ellipse edges into transparency."""
from ..pool.gl import Pass, Built, shaders

ID = "feather"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    sz = float(p["size"]) / 100.0
    if sz <= 0.0 and p["shape"] == "rect":
        return Built([])
    return Built([Pass(SH["main"], {"u_sz": sz, "u_ell": 1 if p["shape"] == "ellipse" else 0, "u_curve": float(p["curve"])})], alpha=True)
