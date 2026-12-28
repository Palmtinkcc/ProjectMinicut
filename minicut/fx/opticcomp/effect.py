"""Optic compensation: wide-angle lens straightening or reverse distortion."""
from ..pool.gl import barrel_pass

ID = "opticcomp"


def build(p, c, w, h, opaque):
    k = float(p["amount"]) / 100.0 * (-0.8 if p["reverse"] else 0.8)
    sc = 1.0 / (1.0 + max(0.0, k) * 0.5) if k > 0 else 1.0 / max(0.3, 1.0 + k * 0.5)
    return barrel_pass(k, 0.0, sc)
