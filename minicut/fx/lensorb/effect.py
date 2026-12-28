"""Lens orb: magnifying glass sphere with rim and specular highlight."""
from ..pool.gl import Pass, Built, shaders

ID = "lensorb"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    cx = w * float(p["cx"]) / 100.0
    cy = h * float(p["cy"]) / 100.0
    R = max(1e-4, min(w, h) * float(p["size"]) / 100.0 * 0.5)
    return Built([Pass(SH["main"], {
        "u_cx": cx,
        "u_cy": cy,
        "u_R": R,
        "u_pow": 1.0 + float(p["power"]) / 100.0,
        "u_shine": float(p["shine"]) / 100.0,
        "u_rim_w": max(1.0, 2.5 * float(c.k)),
    })], alpha=False)
