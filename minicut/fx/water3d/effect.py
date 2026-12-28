"""3D water: perspective lake below the horizon with reflection waves and sun glints."""
import math
from ..pool.gl import Pass, Built, bgr, shaders

ID = "water3d"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    return Built([Pass(SH["main"], {
        "u_hz": h * float(p["horizon"]) / 100.0,
        "u_rip": float(p["ripple"]) * c.k,
        "u_L": max(1.0, float(p["length"]) * c.k),
        "u_dep": 0.6 + 0.8 * float(p["depth"]) / 100.0,
        "u_rf": float(p["reflect"]) / 100.0,
        "u_t": c.lt * float(p["speed"]) * 2.0 * math.pi,
        "u_col": bgr(p["color"]),
    })])
