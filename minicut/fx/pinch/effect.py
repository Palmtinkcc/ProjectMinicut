"""Pinch / Bulge radial distortion inside a circular region."""
from ..pool.gl import Pass, Built, shaders

ID = "pinch"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    k = float(p["amount"]) / 100.0
    if abs(k) < 1e-4:
        return Built([])
    R = max(1e-4, min(w, h) * float(p["radius"]) / 100.0)
    return Built([Pass(SH["main"], {"u_k": k, "u_R": R, "u_c": (w * float(p["cx"]) / 100.0, h * float(p["cy"]) / 100.0)})])
