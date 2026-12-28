"""Fluid distortion (curl noise): divergence-free FBM curl velocity + global max-norm reduction."""
from ..pool.gl import Pass, Built, shaders

ID = "fluidcurl"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"]) * c.k
    if abs(amt) < 1e-4:
        return Built([])
    s = max(1.0, float(p["size"]) * c.k)
    ps = [Pass(SH["grad"], {"u_s": s, "u_t": c.lt * float(p["speed"]), "u_seed": int(p["seed"])}, {}, "fc0", dt="f2")]
    cur = "fc0"
    cw, ch = w, h
    idx = 1
    while cw > 1 or ch > 1:
        nw = max(1, (cw + 3) // 4)
        nh = max(1, (ch + 3) // 4)
        tgt = "fc%d" % idx
        idx += 1
        ps.append(Pass(SH["maxred"], {}, {"u_in": cur}, tgt, size=(nw, nh), dt="f2"))
        cur = tgt
        cw, ch = nw, nh
    ps.append(Pass(SH["warp"], {"u_amt": amt}, {"u_in": "in", "u_g": "fc0", "u_mx": cur}, "main"))
    return Built(ps)
