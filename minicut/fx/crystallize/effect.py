"""Crystallize: Voronoi flat-colored crystal cells with optional cell edges."""
from ..pool.gl import Pass, Built, shaders

ID = "crystallize"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    s = max(1.0, float(p["size"]) * float(c.k))
    return Built([Pass(SH["main"], {
        "u_s": s,
        "u_jit": float(p["jitter"]) / 100.0 * s * 1.6,
        "u_edge": float(p["edge"]) / 100.0 * 0.7,
        "u_seed": int(p["seed"]),
    })], alpha=False)
