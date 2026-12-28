"""Handheld camera smooth wobble using scalar value noise."""
from ..pool.gl import affine_pass
from ...render.fxpack.kit import noise

ID = "handheld"


def build(p, c, w, h, opaque):
    t = c.lt * float(p["speed"])
    sd = int(p["seed"])
    amt = float(p["amount"])
    n1 = float(noise(8, 8, 2, sd + 1, t)[4, 4] - 0.5) * 2.0 * 2.2
    n2 = float(noise(8, 8, 2, sd + 2, t)[4, 4] - 0.5) * 2.0 * 2.2
    n3 = float(noise(8, 8, 2, sd + 3, t)[4, 4] - 0.5) * 2.0 * 2.2
    s = 1.0 + amt / 400.0
    return affine_pass(w, h, n1 * amt * c.k, n2 * amt * c.k, n3 * amt * 0.04, s)
