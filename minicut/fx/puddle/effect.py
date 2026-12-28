"""Puddle: reflective ground puddles with noise shapes, ripples and soft reflection."""
import math
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "puddle"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    base = h * float(p["level"]) / 100.0
    u_refl = {
        "u_base": base,
        "u_s14": max(1.0, 14.0 * c.k),
        "u_s20": max(1.0, 20.0 * c.k),
        "u_rip": float(p["ripple"]) * c.k,
        "u_t": c.lt * float(p["speed"]) * 2.0 * math.pi,
    }
    ps = [Pass(SH["refl"], u_refl, {"u_in": "in"}, "pdr")]
    cur = "pdr"
    bsig = float(p["blur"]) * c.k * 0.2
    if bsig >= 0.35:
        if not opaque:
            from ...render.glfx_lib import _PREM, _UNPREM
            ps.append(Pass(_PREM, {}, {"u_in": cur}, "pdpm"))
            g_ps, g_tgt, _ = gauss_chain(w, h, bsig, bsig, src="pdpm", prefix="pdb", rgba=True)
            ps.extend(g_ps)
            ps.append(Pass(_UNPREM, {}, {"u_in": g_tgt}, "pdun"))
            cur = "pdun"
        else:
            g_ps, cur, _ = gauss_chain(w, h, bsig, bsig, src=cur, prefix="pdb")
            ps.extend(g_ps)
    ps.append(Pass(SH["fin"], {
        "u_base": base,
        "u_s": max(1.0, float(p["size"]) * c.k) * 3.0,
        "u_spr": float(p["spread"]) / 400.0,
        "u_seed": int(p["seed"]),
    }, {"u_in": "in", "u_refl": cur}, "main"))
    return Built(ps)
