"""Block noise: randomly colored squares laid over the picture."""
from ..pool.gl import Pass, Built, bgr, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "blocknoise"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    s = max(1.0, float(p["block"]) * float(c.k))
    sd = (int(p["seed"]) * 7919 + int(float(c.lt) * float(p["rate"])) * 104729) & 0x7FFFFFFF
    mode = p["mode"]
    return Built([Pass(SH["main"], {
        "u_s": s,
        "u_contrast": 1.0 + float(p["contrast"]) / 40.0,
        "u_seed": sd,
        "u_c1": bgr(p["c1"]),
        "u_c2": bgr(p["c2"]),
        "u_mode": BLEND_MODES.get(mode, 6),
        "u_op": op,
    })], alpha=(mode in ALPHA_BLEND_MODES))
