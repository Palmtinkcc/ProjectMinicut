"""Wave warp: sinusoidal flag-like X/Y displacement."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "wavewarp"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    ax = float(p["ax"]) * c.k
    ay = float(p["ay"]) * c.k
    if abs(ax) < 1e-4 and abs(ay) < 1e-4:
        return Built([])
    L = max(1.0, float(p["length"]) * c.k)
    t = c.lt * float(p["speed"]) * 2.0 * math.pi
    return Built([Pass(SH["main"], {"u_a": (ax, ay), "u_k": (2.0 * math.pi) / L, "u_t": t})])
