"""Long flat shadow via O(log L) doubling passes."""
import math
from ..pool.gl import Pass, Built, shadow_under_pass, shaders

ID = "longshadow"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0 or opaque:
        return Built([])
    n = int(max(1.0, float(p["length"]) * c.k))
    a = math.radians(float(p["angle"]))
    dx, dy = math.cos(a), math.sin(a)
    ps = [Pass(SH["prep"], {}, {"u_in": "in"}, "ls0", dt="f2")]
    cur = "ls0"
    covered = 1
    step = 1
    idx = 1
    while covered < n:
        s = min(step, n - covered)
        tgt = "ls%d" % idx
        idx += 1
        ps.append(Pass(SH["step"], {"u_sh": (dx * s, dy * s)}, {"u_in": cur}, tgt, dt="f2"))
        cur = tgt
        covered += s
        step *= 2
    ps.append(shadow_under_pass(cur, p["color"], op))
    return Built(ps, alpha=True)
