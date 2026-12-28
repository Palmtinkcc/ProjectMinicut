"""Dots field: animated breathing/drifting grid of glowing dots (random layout stays on CPU)."""
import math
from ..pool.gl import Pass, Built, gauss_chain, shaders, bgr, BLEND_MODES, ALPHA_BLEND_MODES

ID = "dotsfield"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    if p["layout"] != "grid":
        return None
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    s = max(1.0, float(p["spacing"]) * c.k)
    sz = max(1.0, float(p["size"]) * c.k)
    max_rad = max(1.0, float(int(sz * 1.2)))
    rn = int(math.ceil((max_rad + 0.3 * s + 1.0) / s))
    if rn > 4:
        return None
    t = c.lt * float(p["speed"])
    mode = p["mode"]
    nx = int(w / s) + 2
    ny = int(h / s) + 2
    ps = [Pass(SH["dots"], {"u_s": s, "u_sz": sz, "u_t": t, "u_rn": rn, "u_nx": nx, "u_ny": ny, "u_col": bgr(p["color"])}, {}, "df0", dt="f2")]
    sig = max(0.4, 2.0 * c.k)
    g_ps, g_tgt, _ = gauss_chain(w, h, sig, sig, src="df0", prefix="dfg")
    for q in g_ps:
        q.dt = "f2"
    ps.extend(g_ps)
    ps.append(Pass(SH["fin"], {"u_mode": BLEND_MODES.get(mode, 3), "u_op": op}, {"u_in": "in", "u_cv": "df0", "u_gl": g_tgt}, "main"))
    return Built(ps, alpha=(mode in ALPHA_BLEND_MODES))
