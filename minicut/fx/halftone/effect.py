"""Rotated halftone dot screen (ink/paper or colored dots)."""
import math
from ..pool.gl import Pass, Built, shaders, bgr

ID = "halftone"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    s = max(1.0, float(p["size"]) * c.k)
    a = math.radians(float(p["angle"]))
    return Built([Pass(SH["main"], {
        "u_s": s,
        "u_ca": math.cos(a),
        "u_sa": math.sin(a),
        "u_dot": float(p["dot"]) / 100.0 * 1.4,
        "u_aa": max(0.8, 1.0 * c.k),
        "u_cd": 1 if p["color_dots"] else 0,
        "u_inv": 1 if p["invert"] else 0,
        "u_ink": bgr(p["ink"]),
        "u_paper": bgr(p["paper"]),
    })])
