"""Directional smear via O(log L) doubling passes (bright trails)."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "dirsmear"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"]) / 100.0
    if amt <= 0.0:
        return Built([])
    n = int(max(1.0, float(p["length"]) * c.k))
    a = math.radians(float(p["angle"]))
    dx, dy = math.cos(a), math.sin(a)
    decay = float(p["decay"]) / 100.0
    thr = float(p["threshold"]) / 100.0
    ps = [Pass(SH["prep"], {"u_thr": thr, "u_ob": 1 if p["only_bright"] else 0}, {"u_in": "in"}, "ds0", dt="f2")]
    cur = "ds0"
    covered = 1.0
    step = 1.0
    idx = 1
    while covered < n:
        s = min(step, n - covered)
        w_pow = decay ** (s / max(float(n), 1.0) * 3.0)
        tgt = "ds%d" % idx
        idx += 1
        ps.append(Pass(SH["step"], {"u_sh": (dx * s, dy * s), "u_w": w_pow}, {"u_in": cur}, tgt, dt="f2"))
        cur = tgt
        covered += s
        step *= 2.0
    ps.append(Pass(SH["fin"], {"u_amt": amt}, {"u_in": "in", "u_acc": cur}, "main"))
    return Built(ps)
