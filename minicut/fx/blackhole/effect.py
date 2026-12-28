"""Black hole: gravitational lensing swirl, dark event horizon and glowing accretion ring."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "blackhole"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    sp = float(p["spin"])
    return Built([Pass(SH["main"], {
        "u_c": (w * float(p["cx"]) / 100.0, h * float(p["cy"]) / 100.0),
        "u_R": max(1.0, min(w, h) * float(p["size"]) / 100.0 * 0.5),
        "u_k": float(p["strength"]) / 100.0,
        "u_sgn": 1.0 if sp >= 0.0 else -1.0,
        "u_osc": 1.0 + 0.5 * math.sin(c.lt * abs(sp) * 0.2),
        "u_gl": float(p["glow"]) / 100.0,
        "u_lt3": c.lt * 3.0,
    })])
