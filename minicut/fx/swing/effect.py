"""Pendulum swing around a vertical pivot point."""
import math
from ..pool.gl import affine_pass

ID = "swing"


def build(p, c, w, h, opaque):
    ang = math.sin(c.lt * float(p["speed"]) * 2.0 * math.pi) * float(p["angle"])
    return affine_pass(w, h, 0.0, 0.0, ang, 1.0, 0.5, float(p["pivot"]) / 100.0)
