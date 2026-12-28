"""Lens distortion (k1 barrel/pincushion + k2 edge correction)."""
from ..pool.gl import barrel_pass

ID = "lensdist"


def build(p, c, w, h, opaque):
    k1 = float(p["k1"]) / 100.0
    k2 = float(p["k2"]) / 100.0
    sc = 1.0 / (1.0 + max(0.0, float(p["k1"])) / 100.0 * 0.5) if p["fit"] else 1.0
    return barrel_pass(k1, k2, sc)
