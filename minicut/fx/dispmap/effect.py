"""Displacement map: directional push driven by self luminance or FBM noise, with optional smoothing."""
import math
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "dispmap"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    st = float(p["strength"]) * c.k
    if abs(st) < 1e-4:
        return Built([])
    is_self = 1 if p["source"] == "self" else 0
    ps = [Pass(SH["map"], {
        "u_self": is_self,
        "u_s": max(1.0, float(p["scale"]) * c.k),
        "u_t": c.lt * float(p["speed"]),
        "u_seed": int(p["seed"]),
    }, {"u_in": "in"}, "dm0", dt="f2")]
    cur = "dm0"
    sm = float(p["smooth"]) * c.k * 0.5
    if sm >= 0.35:
        g_ps, cur, _ = gauss_chain(w, h, sm, sm, src=cur, prefix="dms", shrink=(sm > 10.0))
        for q in g_ps:
            q.dt = "f2"
        ps.extend(g_ps)
    a = math.radians(float(p["angle"]))
    ps.append(Pass(SH["warp"], {"u_dir": (math.cos(a) * st, math.sin(a) * st)}, {"u_in": "in", "u_map": cur}, "main"))
    return Built(ps)
