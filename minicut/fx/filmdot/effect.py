"""Film dot: procedural dust specks, vertical scratches and hairs."""
from ..pool.gl import Pass, Built, shaders

ID = "filmdot"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    if a <= 0.0:
        return Built([])
    seed_i = (int(p["seed"]) * 7919 + int(c.lt * 12.0) * 104729) & 0x7FFFFFFF
    return Built([Pass(SH["main"], {
        "u_nd": int(5.0 + a * 120.0),
        "u_ns": int(a * 4.0 * float(p["scratch"]) / 50.0),
        "u_nh": int(a * 6.0),
        "u_sz": float(p["size"]),
        "u_k": c.k,
        "u_seed": seed_i,
    })])
