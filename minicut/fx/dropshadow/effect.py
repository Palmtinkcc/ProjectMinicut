"""Drop shadow behind transparent edges (offset + optional grow + Gaussian blur)."""
import math
from ..pool.gl import Pass, Built, gauss_chain, dilate_passes, shadow_under_pass, shaders

ID = "dropshadow"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0 or opaque:
        return Built([])
    sz = int(float(p["size"]) * c.k)
    if sz > 32:
        return None
    a = math.radians(float(p["angle"]))
    d = float(p["distance"]) * c.k
    ps = [Pass(SH["shift"], {"u_sh": (math.cos(a) * d, math.sin(a) * d)}, {"u_in": "in"}, "ds0", dt="f2")]
    cur = "ds0"
    if sz > 0:
        d_ps, cur = dilate_passes(cur, sz, prefix="dsd")
        ps.extend(d_ps)
    sig = max(0.5, float(p["blur"]) * c.k * 0.5)
    g_ps, cur, _ = gauss_chain(w, h, sig, sig, src=cur, prefix="dsb")
    for q in g_ps:
        q.dt = "f2"
    ps.extend(g_ps)
    ps.append(shadow_under_pass(cur, p["color"], op))
    return Built(ps, alpha=True)
