"""Contour strips: topographic luminance bands with contour lines."""
from ..pool.gl import Pass, Built, bgr, shaders

ID = "contourstrips"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    if a <= 0.0:
        return Built([])
    return Built([Pass(SH["main"], {
        "u_n": float(int(p["bands"])),
        "u_l0": 1.0 - float(p["line"]) / 100.0 * 0.4,
        "u_a": a,
        "u_c1": bgr(p["c1"]),
        "u_c2": bgr(p["c2"]),
        "u_c3": bgr(p["c3"]),
    })])
