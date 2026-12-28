"""Squeeze waist / hourglass distortion along X or Y."""
from ..pool.gl import Pass, Built, shaders

ID = "squeeze"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    k = float(p["amount"]) / 100.0
    if abs(k) < 1e-4:
        return Built([])
    return Built([Pass(SH["main"], {"u_k": k, "u_y": 1 if p["axis"] == "y" else 0})], alpha=True)
