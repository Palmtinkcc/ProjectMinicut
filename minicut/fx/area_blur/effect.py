"""Area blur: Gaussian blur mixed through the effect's area mask plane (u_am)."""
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "area_blur"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    s = float(p["amount"]) * c.k
    if s < 0.35:
        return Built([])
    ps = []
    if not opaque:
        from ...render.glfx_lib import _PREM, _UNPREM
        ps.append(Pass(_PREM, {}, {"u_in": "in"}, "abpm"))
        g_ps, g_tgt, _ = gauss_chain(w, h, s, s, src="abpm", prefix="ab", rgba=True)
        ps.extend(g_ps)
        ps.append(Pass(_UNPREM, {}, {"u_in": g_tgt}, "abun"))
        g_tgt = "abun"
    else:
        g_ps, g_tgt, _ = gauss_chain(w, h, s, s, src="in", prefix="ab")
        ps.extend(g_ps)
    ps.append(Pass(SH["mix"], {"u_opq": 1 if opaque else 0}, {"u_in": "in", "u_bl": g_tgt, "u_am": "am"}, "main"))
    return Built(ps, alpha=not opaque)
