"""Scatter glitch: small square pieces displaced randomly."""
from ..pool.gl import Pass, Built, shaders

ID = "scatterglitch"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    if a <= 0.0:
        return Built([])
    s = max(1.0, float(p["cell"]) * c.k)
    seed_i = (int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0x7FFFFFFF
    return Built([Pass(SH["main"], {
        "u_s": s,
        "u_mx": a * w * 0.12,
        "u_prob": a * 0.9,
        "u_seed": seed_i,
    })])
