"""Lens flare: bright source glow, 5 colored ghost rings and anamorphic streak."""
import math
from ..pool.gl import Pass, Built, bgr, shaders

ID = "lensflare"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"]) / 100.0
    if amt <= 0.0:
        return Built([])
    cx = w * float(p["x"]) / 100.0
    cy = h * float(p["y"]) / 100.0
    dr = float(p["drift"])
    if dr > 0.0:
        cx += math.sin(c.lt * dr * 0.2) * w * 0.05
    s = max(1.0, float(p["size"]) / 100.0 * h)
    ww, hh = (w + 1) // 2, (h + 1) // 2
    return Built([
        Pass(SH["glow"], {
            "u_c": (cx, cy),
            "u_s": s,
            "u_gh": float(p["ghosts"]) / 50.0,
            "u_col": bgr(p["color"]),
        }, {}, "lf0", size=(ww, hh), dt="f2"),
        Pass(SH["fin"], {
            "u_c": (cx, cy),
            "u_s": s,
            "u_str": float(p["streak"]) / 100.0,
            "u_amt": amt,
            "u_col": bgr(p["color"]),
        }, {"u_in": "in", "u_lf": "lf0"}, "main"),
    ], alpha=True)
