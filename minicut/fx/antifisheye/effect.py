"""Anti-fisheye pincushion distortion."""
from ..pool.gl import barrel_pass

ID = "antifisheye"


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    sc = 1.0 / max(0.4, 1.0 - a * 0.3) if p["fit"] else 1.0
    return barrel_pass(-a * 0.6, 0.0, sc)
