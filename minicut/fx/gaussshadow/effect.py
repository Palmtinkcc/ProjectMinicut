"""Gaussian shadow around transparent edges (optional spread + soft blur + strength)."""
from ..pool.gl import Pass, Built, gauss_chain, dilate_passes, shadow_under_pass, shaders

ID = "gaussshadow"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0 or opaque:
        return Built([])
    sp = int(float(p["spread"]) * c.k)
    if sp > 32:
        return None
    ps = [Pass(SH["prep"], {}, {"u_in": "in"}, "gs0", dt="f2")]
    cur = "gs0"
    if sp > 0:
        d_ps, cur = dilate_passes(cur, sp, prefix="gsd")
        ps.extend(d_ps)
    sig = max(0.4, float(p["blur"]) * c.k * 0.5)
    g_ps, cur, _ = gauss_chain(w, h, sig, sig, src=cur, prefix="gsb")
    for q in g_ps:
        q.dt = "f2"
    ps.extend(g_ps)
    ps.append(shadow_under_pass(cur, p["color"], op, gain=1.0 + float(p["strength"]) / 50.0))
    return Built(ps, alpha=True)
