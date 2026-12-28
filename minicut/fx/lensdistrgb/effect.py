"""Lens distortion RGB: different barrel/pincushion bend per color channel."""
from ..pool.gl import Pass, Built, shaders

ID = "lensdistrgb"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    k1 = float(p["k1"]) / 100.0
    sp = float(p["split"]) / 100.0
    k2 = float(p["k2"]) / 100.0
    sc = 1.0 / (1.0 + max(0.0, float(p["k1"])) / 100.0 * 0.5) if p["fit"] else 1.0
    return Built([Pass(SH["main"], {"u_k1": k1, "u_sp": sp, "u_k2": k2, "u_sc": sc})])
