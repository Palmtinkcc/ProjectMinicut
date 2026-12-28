"""Dark glow (fxpack): dark colored halo around low-luminance regions."""
from ..pool.gl import Pass, Built, gauss_chain, shaders, bgr

ID = "darkglow"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    if a <= 0.0:
        return Built([])
    r = max(0.4, float(p["radius"]) * c.k)
    ps = [Pass(SH["prep"], {"u_thr": float(p["threshold"]) / 100.0}, {"u_in": "in"}, "dg0", dt="f2")]
    g_ps, g_tgt, _ = gauss_chain(w, h, r, r, src="dg0", prefix="dgb")
    for q in g_ps:
        q.dt = "f2"
    ps.extend(g_ps)
    ps.append(Pass(SH["fin"], {"u_a": a, "u_col": bgr(p["color"])}, {"u_in": "in", "u_gl": g_tgt}, "main"))
    return Built(ps)
