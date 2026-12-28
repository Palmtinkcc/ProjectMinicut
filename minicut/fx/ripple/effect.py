"""Circular ripple spreading from a center point."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "ripple"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"]) * c.k
    if abs(amt) < 1e-4:
        return Built([])
    L = max(1.0, float(p["length"]) * c.k)
    reach = float(p["reach"])
    inv_env = (1.0 / max(1e-4, min(w, h) * reach / 100.0 * 2.0)) if reach < 200.0 else 0.0
    return Built([Pass(SH["main"], {
        "u_c": (w * float(p["cx"]) / 100.0, h * float(p["cy"]) / 100.0),
        "u_k": (2.0 * math.pi) / L,
        "u_ph": c.lt * float(p["speed"]) * 2.0 * math.pi,
        "u_amt": amt,
        "u_ienv": inv_env,
    })])
