"""Fisheye barrel distortion."""
from ..pool.gl import barrel_pass

ID = "fisheye"


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    sc = 1.0 / (1.0 + a * 0.6) if p["fit"] else 1.0
    return barrel_pass(a * 1.2, 0.0, sc)
