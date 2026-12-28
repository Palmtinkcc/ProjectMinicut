"""Neon edge: glowing neon tube outlines on a darkened picture."""
from ..pool.gl import Pass, Built, edges_passes, gauss_chain, shaders, bgr

ID = "neonedge"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    ps = edges_passes(w, h, 1.2, c.k, out="edges")
    ps.append(Pass(SH["core"], {}, {"u_in": "edges"}, "core", dt="f2"))
    gl = float(p["glow"]) * c.k
    g1_ps, g1_tgt, _ = gauss_chain(w, h, max(0.4, gl * 0.3), max(0.4, gl * 0.3), src="core", prefix="n1")
    for q in g1_ps:
        q.dt = "f2"
    ps.extend(g1_ps)
    g2_ps, g2_tgt, _ = gauss_chain(w, h, max(0.4, gl), max(0.4, gl), src="core", prefix="n2")
    for q in g2_ps:
        q.dt = "f2"
    ps.extend(g2_ps)
    ps.append(Pass(SH["main"], {"u_col": bgr(p["color"]), "u_dim": float(p["dim"]) / 100.0},
                   {"u_in": "in", "u_core": "core", "u_g1": g1_tgt, "u_g2": g2_tgt}, "main"))
    return Built(ps)
