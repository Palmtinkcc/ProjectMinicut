"""Directional gradient shadow overlay."""
import math
from ..pool.gl import Pass, Built, shaders, bgr

ID = "gradshadow"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    x0, y0, x1, y1 = getattr(c, "inner", None) or (0, 0, w, h)      # the media (the whole picture unless it spills)
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    a = math.radians(float(p["angle"]))
    ca, sa = math.cos(a), math.sin(a)
    e = max(1e-4, (abs(ca) * w / float(h) + abs(sa)) * 0.5)
    return Built([Pass(SH["main"], {
        "u_ca": ca,
        "u_mh": float(y1 - y0),
        "u_sa": sa,
        "u_e": e,
        "u_sz": float(p["size"]) / 100.0,
        "u_curve": float(p["curve"]),
        "u_col": bgr(p["color"]),
        "u_op": op,
    })])
