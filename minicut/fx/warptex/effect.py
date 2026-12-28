"""Warp texture: checker or stripes pattern swirled by FBM noise."""
from ..pool.gl import Pass, Built, bgr, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "warptex"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    s = max(1.0, float(p["scale"]) * c.k) * 2.0
    mode = p["mode"]
    return Built([Pass(SH["main"], {
        "u_s": s,
        "u_t": c.lt * float(p["speed"]),
        "u_wp": float(p["warp"]) / 10.0 * s,
        "u_str": 1 if p["pattern"] == "stripes" else 0,
        "u_seed": int(p["seed"]),
        "u_c1": bgr(p["c1"]),
        "u_c2": bgr(p["c2"]),
        "u_mode": BLEND_MODES.get(mode, 2),
        "u_op": op,
    })], alpha=(mode in ALPHA_BLEND_MODES))
