"""Directional blur: one-sided comet or centered motion blur (premultiplied on transparent)."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "dirblur"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    L = float(p["length"]) * c.k
    steps = int(p["steps"])
    n = steps if not c.fast else max(6, steps // 2)
    if L < 0.01 or n < 2:
        return Built([])
    a = math.radians(float(p["angle"]))
    u = {
        "u_d": (math.cos(a) * L, math.sin(a) * L),
        "u_n": n,
        "u_bias": 0.0 if p["onesided"] else 0.5,
    }
    if opaque:
        return Built([Pass(SH["blur"], u)])
    from ...render.glfx_lib import _PREM, _UNPREM
    return Built([
        Pass(_PREM, {}, {"u_in": "in"}, "dbpm", dt="f2"),
        Pass(SH["blur"], u, {"u_in": "dbpm"}, "dbac", dt="f2"),
        Pass(_UNPREM, {}, {"u_in": "dbac"}, "main"),
    ], alpha=True)
