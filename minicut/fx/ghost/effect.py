"""Ghost echo copies trailing behind the picture."""
import math
from ..pool.gl import Pass, Built, shaders, bgr

ID = "ghost"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    n = int(p["count"])
    if n < 1:
        return Built([])
    a = math.radians(float(p["angle"]))
    st = float(p["distance"]) * c.k
    return Built([Pass(SH["main"], {
        "u_n": n,
        "u_d": (math.cos(a) * st, math.sin(a) * st),
        "u_fade": float(p["fade"]) / 100.0,
        "u_tint": bgr(p["tint"]),
    })], alpha=True)
