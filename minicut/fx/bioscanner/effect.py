"""Bioscanner 3D: sweeping scan beam revealing a glowing wireframe grid."""
from ..pool.gl import Pass, Built, bgr, shaders

ID = "bioscanner"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    return Built([Pass(SH["main"], {
        "u_col": bgr(p["color"]),
        "u_pos": (c.lt * float(p["speed"]) * 0.25) % 1.0,
        "u_bw": float(p["width"]) / 100.0 * 0.3 + 1e-3,
        "u_gs": max(1.0, float(p["grid"]) * c.k),
    })])
