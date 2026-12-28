"""Money filter: engraved banknote lines and rosette pattern."""
import math
from ..pool.gl import Pass, Built, bgr, gauss_chain, shaders

ID = "money"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    sp = max(1.0, float(p["spacing"]) * float(c.k))
    a = math.radians(float(p["angle"]))
    passes = [Pass(SH["lum"], {}, {"u_in": "in"}, "mn_l", dt="f2")]
    sb = max(0.5, 0.8 * float(c.k))
    g_passes, cur, _ = gauss_chain(w, h, sb, sb, src="mn_l", prefix="mn_b", shrink=False)
    for gp in g_passes:
        gp.dt = "f2"
    passes.extend(g_passes)
    passes.append(Pass(SH["main"], {
        "u_sp": sp,
        "u_dir": (math.cos(a), math.sin(a)),
        "u_s24": max(1.0, 24.0 * float(c.k)),
        "u_s70": max(1.0, 70.0 * float(c.k)),
        "u_s20": max(1.0, 20.0 * float(c.k)),
        "u_curve": float(p["curve"]) / 100.0,
        "u_rosette": float(p["rosette"]) / 100.0,
        "u_ink": bgr(p["ink"]),
        "u_paper": bgr(p["paper"]),
    }, {"u_in": "in", "u_lum": cur}, "main"))
    return Built(passes, alpha=False)
