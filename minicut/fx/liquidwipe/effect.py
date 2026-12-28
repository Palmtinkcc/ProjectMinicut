"""Liquid wipe transition with wavy noise boundary and bright rim."""
import math
from ..pool.gl import Pass, Built, prog, shaders

ID = "liquidwipe"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    a = math.radians(float(p["angle"]))
    ca, sa = math.cos(a), math.sin(a)
    ext = abs(w * ca) + abs(h * sa)
    pos = (pr * 1.2 - 0.1) * ext - ext * 0.5
    return Built([Pass(SH["main"], {
        "u_dir": (ca, sa),
        "u_ext": ext,
        "u_pos": pos,
        "u_wob": float(p["wobble"]) / 100.0,
        "u_s70": max(1.0, 70.0 * c.k),
        "u_s40": max(1.0, 40.0 * c.k),
        "u_s10": max(1.0, 10.0 * c.k),
        "u_lt": c.lt,
        "u_seed": int(p["seed"]),
    })], alpha=True)
