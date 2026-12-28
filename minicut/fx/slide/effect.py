"""Straight-line oscillating slide."""
import math
from ..pool.gl import affine_pass

ID = "slide"


def build(p, c, w, h, opaque):
    a = math.radians(float(p["angle"]))
    d = math.sin(c.lt * float(p["speed"]) * 2.0 * math.pi) * float(p["distance"]) * c.k
    return affine_pass(w, h, math.cos(a) * d, math.sin(a) * d)
