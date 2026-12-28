"""Heartbeat scale pulse."""
import math
from ..pool.gl import affine_pass

ID = "pulse"


def build(p, c, w, h, opaque):
    s = max(0.05, 1.0 + math.sin(c.lt * float(p["speed"]) * 2.0 * math.pi) * float(p["amount"]) / 100.0 * 0.5)
    return affine_pass(w, h, 0.0, 0.0, 0.0, s)
