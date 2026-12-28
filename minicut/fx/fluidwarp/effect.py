"""Fluid warp: iterative particle advection along an FBM angle velocity field."""
from ..pool.gl import Pass, Built, shaders

ID = "fluidwarp"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"]) * c.k
    steps = int(p["steps"])
    if abs(amt) < 1e-4 or steps < 1:
        return Built([])
    s = max(1.0, float(p["size"]) * c.k)
    return Built([
        Pass(SH["field"], {"u_s": s, "u_t": c.lt * float(p["speed"]), "u_seed": int(p["seed"])}, {}, "fw0", dt="f2"),
        Pass(SH["advect"], {"u_steps": steps, "u_st": amt / float(steps)}, {"u_in": "in", "u_v": "fw0"}, "main"),
    ])
