"""Swirl / whirlpool twist around a center (matches fxpack/warp.py:fx_swirl)."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "swirl"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    ang = math.radians(float(p["angle"]) + c.lt * float(p["spin"]))
    if abs(ang) < 1e-5:
        return Built([])
    R = max(1e-4, min(w, h) * float(p["radius"]) / 100.0)
    return Built([Pass(SH["main"], {"u_ang": ang, "u_R": R, "u_c": (w * float(p["cx"]) / 100.0, h * float(p["cy"]) / 100.0)})])
