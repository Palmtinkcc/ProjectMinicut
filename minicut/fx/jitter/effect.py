"""Smooth interpolated random trembling (jitter)."""
import numpy as np
from ..pool.gl import affine_pass

ID = "jitter"


def build(p, c, w, h, opaque):
    rate = float(p["rate"])
    t = c.lt * rate
    i = int(t)
    f = t - i
    sd = int(p["seed"])
    a = np.random.default_rng(sd * 7 + i)
    b = np.random.default_rng(sd * 7 + i + 1)
    v = a.uniform(-1, 1, 3) * (1.0 - f) + b.uniform(-1, 1, 3) * f
    return affine_pass(w, h, float(v[0]) * float(p["amount"]) * c.k, float(v[1]) * float(p["amount"]) * c.k, float(v[2]) * float(p["tilt"]))
