"""Circle wipe mask transition."""
import math
from ..pool.gl import Pass, Built, prog, shaders

ID = "circlewipe"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    cx, cy = w * float(p["cx"]) / 100.0, h * float(p["cy"]) / 100.0
    far = max(math.hypot(cx, cy), math.hypot(w - cx, cy), math.hypot(cx, h - cy), math.hypot(w - cx, h - cy))
    return Built([Pass(SH["main"], {
        "u_c": (cx, cy),
        "u_r": pr * far,
        "u_soft": max(1.0, float(p["feather"]) * c.k),
        "u_hole": 1 if p["hole"] else 0,
    })], alpha=True)
