"""Pulsing directional blur (old move blur): time-modulated directional motion blur."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "moveblur"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    k = 0.5 - 0.5 * math.cos(2.0 * math.pi * c.lt / max(0.2, float(p["period"])))
    L = float(p["length"]) * k * c.k
    if L < 0.5:
        return Built([])
    a = math.radians(float(p["angle"]) + c.lt * float(p["turn"]))
    n = 14 if c.fast else 20
    u = {"u_d": (math.cos(a) * L, math.sin(a) * L), "u_n": n}
    if opaque:
        return Built([Pass(SH["blur"], u)])
    from ...render.glfx_lib import _PREM, _UNPREM
    return Built([
        Pass(_PREM, {}, {"u_in": "in"}, "mbpm", dt="f2"),
        Pass(SH["blur"], u, {"u_in": "mbpm"}, "mbac", dt="f2"),
        Pass(_UNPREM, {}, {"u_in": "mbac"}, "main"),
    ], alpha=True)
