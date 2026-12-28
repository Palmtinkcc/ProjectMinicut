"""Random shake (translation + tilt) stepped at shakes/sec."""
import numpy as np
from ..pool.gl import affine_pass

ID = "shake"


def build(p, c, w, h, opaque):
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0xFFFFFFFF)
    a = float(p["amount"])
    tx = float(r.normal(0, a * 0.5)) * c.k
    ty = float(r.normal(0, a * 0.5)) * c.k
    rot = float(r.normal(0, float(p["tilt"]) * 0.4))
    return affine_pass(w, h, tx, ty, rot, 1.0, 0.5, 0.5)
