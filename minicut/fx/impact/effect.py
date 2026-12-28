"""Impact shake: punch zoom and decaying oscillation on each hit."""
import math
import numpy as np
from ..pool.gl import affine_pass

ID = "impact"


def build(p, c, w, h, opaque):
    rate = float(p["rate"])
    ph = (c.lt * rate) % 1.0
    k = math.exp(-ph * float(p["decay"]))
    r = np.random.default_rng(int(p["seed"]) + int(c.lt * rate) * 31)
    ang = float(r.uniform(0, 6.28))
    d = float(p["strength"]) * k * math.cos(ph * 60.0)
    rot = float(r.normal(0, 1)) * k * float(p["tilt"])
    sc = 1.0 + float(p["zoom"]) / 100.0 * k
    return affine_pass(w, h, math.cos(ang) * d * c.k, math.sin(ang) * d * c.k, rot, sc)
