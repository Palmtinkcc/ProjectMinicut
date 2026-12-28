"""Offset shift with optional wrap-around tiling."""
from ..pool.gl import Pass, Built, shaders

ID = "offset"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    ox = int(round(float(p["x"]) * c.k))
    oy = int(round(float(p["y"]) * c.k))
    if ox == 0 and oy == 0:
        return Built([])
    wrap = 1 if p.get("wrap", True) else 0
    return Built([Pass(SH["main"], {"u_off": (ox, oy), "u_wrap": wrap})], alpha=(wrap == 0))
