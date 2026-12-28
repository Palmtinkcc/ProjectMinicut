"""Paper burn: scorched charring front, glowing ember edge, and rising sparks."""
import math
from ..pool.gl import Pass, Built, prog, shaders

ID = "paperburn"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    ox, oy = w * float(p["x"]) / 100.0, h * float(p["y"]) / 100.0
    far = max(math.hypot(ox, oy), math.hypot(w - ox, oy), math.hypot(ox, h - oy), math.hypot(w - ox, h - oy))
    return Built([Pass(SH["main"], {
        "u_o": (ox, oy),
        "u_far": max(1.0, far),
        "u_s": max(1.0, float(p["scale"]) * c.k) * 2.0,
        "u_t": pr * 1.15 - 0.1,
        "u_band": float(p["char"]) / 100.0 * 0.12 + 0.01,
        "u_pr": pr,
        "u_k": c.k,
        "u_sp": int(40.0 * min(1.0, pr * 3.0) * (1 if pr < 0.98 else 0)),
        "u_seed": int(p["seed"]),
    })], alpha=True)
