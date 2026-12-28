"""Psykoblobs: psychedelic FBM rainbow bands that warp and blend over the picture."""
from ..pool.gl import Pass, Built, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "psykoblobs"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    mode = p["mode"]
    return Built([Pass(SH["main"], {
        "u_s": max(1.0, float(p["scale"]) * c.k) * 3.0,
        "u_t": c.lt * float(p["speed"]),
        "u_bands": float(int(p["bands"])),
        "u_hue": float(p["hue"]) / 360.0,
        "u_wp": 40.0 * c.k * float(p["warp"]) / 100.0,
        "u_seed": int(p["seed"]),
        "u_mode": BLEND_MODES.get(mode, 0),
        "u_op": op,
    })], alpha=(mode in ALPHA_BLEND_MODES))
