"""Glass surface: ribbed (reeded) refraction with frost blur and shine (frosted/bumpy stay on CPU)."""
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "glass"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    if p["kind"] != "reeded":
        return None
    s = max(1.0, float(p["size"]) * c.k)
    st = float(p["strength"]) * c.k
    sh = float(p["shine"]) / 100.0 * 0.6
    frost = float(p["frost"])
    fsig = frost * c.k * 0.15
    if frost <= 0.0 or fsig < 0.35:
        min_a = 0.8 if frost > 0.0 else 0.0
        return Built([Pass(SH["reed"], {"u_s": s, "u_st": st, "u_sh": sh, "u_mina": min_a})], alpha=(frost > 0.0 and not opaque))
    ps = [Pass(SH["reed"], {"u_s": s, "u_st": st, "u_sh": 0.0, "u_mina": 0.0}, {"u_in": "in"}, "gr")]
    if not opaque:
        from ...render.glfx_lib import _PREM, _UNPREM
        ps.append(Pass(_PREM, {}, {"u_in": "gr"}, "gpm"))
        g_ps, g_tgt, _ = gauss_chain(w, h, fsig, fsig, src="gpm", prefix="gb", rgba=True)
        ps.extend(g_ps)
        ps.append(Pass(_UNPREM, {}, {"u_in": g_tgt}, "gbl"))
        g_tgt = "gbl"
    else:
        g_ps, g_tgt, _ = gauss_chain(w, h, fsig, fsig, src="gr", prefix="gb")
        ps.extend(g_ps)
    ps.append(Pass(SH["fin"], {"u_s": s, "u_sh": sh}, {"u_in": "gr", "u_blur": g_tgt}, "main"))
    return Built(ps, alpha=not opaque)
