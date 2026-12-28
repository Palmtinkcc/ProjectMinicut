"""Ribbon twist around the vertical axis."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "twist"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    ang = math.radians(float(p["angle"]))
    sp = math.radians(c.lt * float(p["spin"]))
    lift = float(p["lift"]) / 100.0 * 0.5
    if abs(ang) < 1e-5 and abs(sp) < 1e-5:
        return Built([])
    return Built([Pass(SH["main"], {"u_ang": ang, "u_sp": sp, "u_lift": lift})])
