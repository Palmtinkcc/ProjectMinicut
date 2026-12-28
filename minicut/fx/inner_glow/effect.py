"""Inner glow emitted inward from the layer's alpha edge."""
from ..pool.gl import Pass, Built, gauss_chain, shaders, bgr

ID = "inner_glow"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    if a <= 0.0 or opaque:
        return Built([])
    r = max(0.5, float(p["radius"]) * c.k)
    ps = [Pass(SH["prep"], {}, {"u_in": "in"}, "ig0", dt="f2")]
    g_ps, g_tgt, _ = gauss_chain(w, h, r, r, src="ig0", prefix="igb", shrink=(r > 10.0))
    for q in g_ps:
        q.dt = "f2"
    ps.extend(g_ps)
    ps.append(Pass(SH["fin"], {"u_a": a, "u_col": bgr(p["color"])}, {"u_in": "in", "u_er": g_tgt}, "main"))
    return Built(ps)
