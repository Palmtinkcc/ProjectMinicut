"""Vertical bounce with optional landing squash."""
import math
from ..pool.gl import affine_pass, affine_matrix_pass

ID = "bounce"


def build(p, c, w, h, opaque):
    ph = (c.lt * float(p["speed"])) % 1.0
    s = abs(math.sin(ph * math.pi))
    y = -s * float(p["height"])
    sq_p = float(p["squash"])
    if sq_p <= 0.0:
        return affine_pass(w, h, 0.0, y * c.k, 0.0, 1.0, 0.5, 1.0)
    sq = 1.0 - 0.12 * sq_p / 100.0 * (1.0 - s)
    M = ((1.0 + (1.0 - sq), 0.0, -w * (1.0 - sq) / 2.0),
         (0.0, sq, y * c.k + h * (1.0 - sq)))
    return affine_matrix_pass(M)
