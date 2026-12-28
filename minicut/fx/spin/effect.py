"""Continuous rotation around a center point."""
from ..pool.gl import Built, affine_pass

ID = "spin"


def build(p, c, w, h, opaque):
    rot = c.lt * float(p["speed"])
    if abs(rot % 360.0) < 1e-4:
        return Built([])
    return affine_pass(w, h, 0.0, 0.0, rot, 1.0, float(p["cx"]) / 100.0, float(p["cy"]) / 100.0)
