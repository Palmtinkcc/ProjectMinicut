"""Plasma wipe transition with glowing energy front."""
from ..pool.gl import Pass, Built, prog, bgr, shaders

ID = "plasmawipe"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    x0, y0, x1, y1 = getattr(c, "inner", None) or (0, 0, w, h)      # the media (the whole picture unless it spills)
    pr = prog(p, c)
    t = c.lt * float(p["speed"])
    k = 12.0 / max(1.0, float(p["scale"]) / 20.0)
    return Built([Pass(SH["main"], {
        "u_pr": pr,
        "u_mh": float(y1 - y0),
        "u_t": t,
        "u_k": k,
        "u_c1": bgr(p["c1"]),
        "u_c2": bgr(p["c2"]),
    })], alpha=True)
