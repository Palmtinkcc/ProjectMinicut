"""3D Cylinder: wraps the layer around a turning cylinder with shading."""
import math
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "cylinder"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    x0, y0, x1, y1 = getattr(c, "inner", None) or (0, 0, w, h)      # the media (the whole picture unless it spills)
    R = float(p["size"]) / 100.0 * 0.5
    ry = math.radians(float(p["ry"]) + c.lt * float(p["spin"]))
    ps = [
        Pass(SH["mask"], {"u_R": R, "u_mh": float(y1 - y0)}, {}, "cym", dt="f2"),
    ]
    g_ps, g_tgt, _ = gauss_chain(w, h, 0.8, 0.8, src="cym", prefix="cyb", shrink=False)
    for q in g_ps:
        q.dt = "f2"
    ps.extend(g_ps)
    ps.append(Pass(SH["main"], {"u_R": R, "u_org": (x0, y0), "u_msz": (x1 - x0, y1 - y0), "u_ry": ry, "u_light": float(p["light"]) / 100.0},
                   {"u_in": "in", "u_msk": g_tgt}, "main"))
    return Built(ps, alpha=True)
