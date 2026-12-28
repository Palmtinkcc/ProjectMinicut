"""Spherize bulge / pinch across the elliptical layer frame."""
from ..pool.gl import Pass, Built, shaders

ID = "spherize"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"]) / 100.0
    if abs(amt) < 0.01:
        return Built([])
    return Built([Pass(SH["main"], {"u_a": amt})])
