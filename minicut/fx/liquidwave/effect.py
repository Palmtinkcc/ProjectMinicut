"""Liquid wave: dual-frequency sinusoidal wobble."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "liquidwave"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) * c.k
    if abs(a) < 1e-4:
        return Built([])
    s = max(1.0, float(p["length"]) * c.k)
    t = c.lt * float(p["speed"]) * 2.0 * math.pi
    return Built([Pass(SH["main"], {"u_a": a, "u_s": s, "u_t": t})])
