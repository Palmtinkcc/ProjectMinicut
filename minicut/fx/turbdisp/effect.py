"""Turbulent displace: FBM noise X/Y pixel displacement."""
from ..pool.gl import Pass, Built, shaders

ID = "turbdisp"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"]) * c.k
    if abs(amt) < 1e-4:
        return Built([])
    s = max(1.0, float(p["size"]) * c.k)
    return Built([Pass(SH["main"], {
        "u_amt": amt,
        "u_s": s,
        "u_t": c.lt * float(p["speed"]),
        "u_oct": int(p["detail"]),
        "u_seed": int(p["seed"]),
    })])
