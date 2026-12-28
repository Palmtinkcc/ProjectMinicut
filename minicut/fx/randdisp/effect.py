"""Random displacement jumps at a stepped rate."""
import numpy as np
from ..pool.gl import affine_pass

ID = "randdisp"


def build(p, c, w, h, opaque):
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * float(p["rate"])) * 104729) & 0xFFFFFFFF)
    tx = float(r.uniform(-1, 1)) * float(p["x"]) * c.k
    ty = float(r.uniform(-1, 1)) * float(p["y"]) * c.k
    return affine_pass(w, h, tx, ty)
