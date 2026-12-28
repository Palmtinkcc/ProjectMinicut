"""Gradient flow: smooth colors that flow and swirl like silk."""
import math
from ..pool.gl import Pass, Built, bgr, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "gradflow"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    x0, y0, x1, y1 = getattr(c, "inner", None) or (0, 0, w, h)
    rh = max(1.0, float(y1 - y0))
    a = math.radians(float(p["angle"]))
    k = 3.0 / max(0.2, float(p["scale"]) / 30.0)
    s = max(1.0, float(p["scale"]) * float(c.k)) * 8.0
    mode = p["mode"]
    return Built([Pass(SH["main"], {
        "u_rh": rh,
        "u_dir": (math.cos(a) * k, math.sin(a) * k),
        "u_s": s,
        "u_t": float(c.lt) * float(p["speed"]),
        "u_warp": float(p["warp"]) / 20.0,
        "u_seed": int(p["seed"]),
        "u_c1": bgr(p["c1"]),
        "u_c2": bgr(p["c2"]),
        "u_c3": bgr(p["c3"]),
        "u_mode": BLEND_MODES.get(mode, 2),
        "u_op": op,
    })], alpha=(mode in ALPHA_BLEND_MODES))
