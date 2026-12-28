"""Turbulence: billowing fire/smoke procedural pattern."""
from ..pool.gl import Pass, Built, bgr, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "turbulence"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    s = max(1.0, float(p["scale"]) * c.k) * 4.0
    mode = p["mode"]
    return Built([Pass(SH["main"], {
        "u_s": s,
        "u_t": c.lt * float(p["speed"]),
        "u_sharp": 1.0 + float(p["sharp"]) / 30.0,
        "u_fade": float(p["fade"]) / 100.0 * 0.8,
        "u_seed": int(p["seed"]),
        "u_c1": bgr(p["c1"]),
        "u_c2": bgr(p["c2"]),
        "u_c3": bgr(p["c3"]),
        "u_mode": BLEND_MODES.get(mode, 4),
        "u_op": op,
    })], alpha=(mode in ALPHA_BLEND_MODES))
