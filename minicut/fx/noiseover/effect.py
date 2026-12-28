"""Noise overlay: animated mono or RGB grain blended over the picture."""
from ..pool.gl import Pass, Built, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "noiseover"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["amount"]) / 100.0
    if op <= 0.0:
        return Built([])
    s = max(1.0, float(p["size"]) * c.k)
    seed_i = (int(p["seed"]) * 7919 + int(c.lt * float(p["rate"])) * 104729) & 0x7FFFFFFF
    mode = p["mode"]
    return Built([Pass(SH["main"], {
        "u_s": s,
        "u_op": op,
        "u_mono": 1 if p["mono"] else 0,
        "u_mode": BLEND_MODES.get(mode, 6),
        "u_seed": seed_i,
    })], alpha=(mode in ALPHA_BLEND_MODES))
