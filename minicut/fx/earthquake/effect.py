"""Heavy rumbling earthquake shake."""
import math
from ..pool.gl import affine_pass

ID = "earthquake"


def build(p, c, w, h, opaque):
    t = c.lt * float(p["speed"])
    a = float(p["amount"])
    tx = (math.sin(t * 7.1) * a * 0.6 + math.sin(t * 17.3) * a * 0.4) * c.k
    ty = math.sin(t * 11.7 + 1.0) * a * c.k
    rot = math.sin(t * 5.3) * float(p["tilt"])
    return affine_pass(w, h, tx, ty, rot)
