"""Water wave: sinusoidal underwater refraction with shading."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "waterwave"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    s = max(1.0, float(p["length"]) * c.k)
    t = c.lt * float(p["speed"]) * 2.0 * math.pi
    return Built([Pass(SH["main"], {
        "u_a": (float(p["ax"]) * c.k, float(p["ay"]) * c.k),
        "u_s": s,
        "u_t": t,
        "u_sh": float(p["shade"]) / 100.0 * 0.15,
    })])
