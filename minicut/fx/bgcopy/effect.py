"""Copy background (self-copy): zoomed, blurred and dimmed copy placed behind transparent areas."""
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "bgcopy"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    if opaque:
        return Built([])
    sc = max(1e-3, float(p["scale"]) / 100.0)
    dim = 1.0 - float(p["dim"]) / 100.0
    ps = [Pass(SH["scale"], {"u_isc": 1.0 / sc}, {"u_in": "in"}, "bc0")]
    cur = "bc0"
    sig = float(p["blur"]) * c.k * 0.6
    if sig >= 0.35:
        from ...render.glfx_lib import _PREM, _UNPREM
        ps.append(Pass(_PREM, {}, {"u_in": cur}, "bcpm"))
        g_ps, g_tgt, _ = gauss_chain(w, h, sig, sig, src="bcpm", prefix="bcb", rgba=True)
        ps.extend(g_ps)
        ps.append(Pass(_UNPREM, {}, {"u_in": g_tgt}, "bcun"))
        cur = "bcun"
    ps.append(Pass(SH["fin"], {"u_dim": dim}, {"u_in": "in", "u_bg": cur}, "main"))
    return Built(ps, alpha=True)
