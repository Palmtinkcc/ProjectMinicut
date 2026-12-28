"""Melting screen: vertical column drips leaving transparent void at the top."""
import numpy as np
from ..pool.gl import Pass, Built, prog, shaders

ID = "melting"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    x0, y0, x1, y1 = getattr(c, "inner", None) or (0, 0, w, h)      # the media (the whole picture unless it spills)
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    s = max(1.0, float(p["width"]) * c.k)
    nc = int((x1 - x0) / s) + 3
    col = np.random.default_rng(int(p["seed"])).random(nc).astype(np.float32)
    return Built([Pass(SH["main"], {
        "u_pr": pr,
        "u_org": (x0, y0), "u_msz": (x1 - x0, y1 - y0),
        "u_s3": s * 3.0,
        "u_nc": nc,
        "u_col": tuple(col.tolist()) + (0.0,) * max(0, 512 - nc),
    })], alpha=True)
