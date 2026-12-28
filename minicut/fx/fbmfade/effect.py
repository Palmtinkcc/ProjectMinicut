"""FBM time displace fade: swirling displacement whose amplitude pulses over time."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "fbmfade"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    per = max(0.2, float(p["period"]))
    env = 0.5 - 0.5 * math.cos(2.0 * math.pi * c.lt / per)
    amt = float(p["amount"]) * c.k * env
    if abs(amt) < 1e-4:
        return Built([])
    return Built([Pass(SH["main"], {
        "u_amt": amt,
        "u_s": max(1.0, float(p["size"]) * c.k),
        "u_t": c.lt * float(p["speed"]),
        "u_seed": int(p["seed"]),
    })])
