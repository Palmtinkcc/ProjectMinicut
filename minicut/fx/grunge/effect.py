"""Grunge: FBM dirt texture plus scratches blended over the picture."""
from ..pool.gl import Pass, Built, bgr, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "grunge"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    if a <= 0.0:
        return Built([])
    s = max(1.0, float(p["scale"]) * c.k)
    mode = p["mode"]
    return Built([Pass(SH["main"], {
        "u_a": a,
        "u_s6": s * 6.0,
        "u_s04": max(2.0, s * 0.4),
        "u_con": 2.0 + float(p["contrast"]) / 20.0,
        "u_sc": int(p["scratches"]),
        "u_seed": int(p["seed"]),
        "u_col": bgr(p["color"]),
        "u_mode": BLEND_MODES.get(mode, 0),
    })], alpha=(mode in ALPHA_BLEND_MODES))
