"""Distort RGB: per-channel wave warp (the noise pattern stays on the CPU)."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "distortrgb"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    if p["kind"] != "wave":
        return None
    amp = float(p["amount"]) * c.k
    if abs(amp) < 1e-4:
        return Built([])
    s = max(1.0, float(p["size"]) * c.k)
    t2 = c.lt * float(p["speed"]) * 2.0
    return Built([Pass(SH["main"], {"u_amp": amp, "u_k": (2.0 * math.pi) / s, "u_t2": t2})])
