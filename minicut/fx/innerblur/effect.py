"""Inner blur: blurs the center while keeping edges sharp."""
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "innerblur"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    sig = float(p["amount"]) * c.k * 0.5
    if sig < 0.35:
        return Built([])
    ps = []
    if not opaque:
        from ...render.glfx_lib import _PREM, _UNPREM
        ps.append(Pass(_PREM, {}, {"u_in": "in"}, "ibpm"))
        g_ps, g_tgt, _ = gauss_chain(w, h, sig, sig, src="ibpm", prefix="ib", rgba=True)
        ps.extend(g_ps)
        ps.append(Pass(_UNPREM, {}, {"u_in": g_tgt}, "ibun"))
        g_tgt = "ibun"
    else:
        g_ps, g_tgt, _ = gauss_chain(w, h, sig, sig, src="in", prefix="ib")
        ps.extend(g_ps)
    b = float(p["border"]) / 100.0 * 0.5
    f = float(p["feather"]) / 100.0 * 0.5
    ps.append(Pass(SH["main"], {"u_b": b, "u_f": f}, {"u_in": "in", "u_blur": g_tgt}, "main"))
    return Built(ps, alpha=not opaque)
