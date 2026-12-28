"""Isoline: topographic contour lines from FBM heightfield."""
from ..pool.gl import Pass, Built, bgr, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "isoline"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    mode = p["mode"]
    return Built([Pass(SH["main"], {
        "u_s": max(1.0, float(p["scale"]) * c.k) * 4.0,
        "u_t": c.lt * float(p["speed"]),
        "u_lv": float(int(p["levels"])),
        "u_w": float(p["width"]) / 100.0 * 0.6 + 0.03,
        "u_seed": int(p["seed"]),
        "u_c1": bgr(p["c1"]),
        "u_c2": bgr(p["c2"]),
        "u_mode": BLEND_MODES.get(mode, 2),
        "u_op": op,
    })], alpha=(mode in ALPHA_BLEND_MODES))
