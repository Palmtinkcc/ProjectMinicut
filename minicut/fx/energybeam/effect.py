"""Energy beam: midpoint-displacement crackling lightning segments + dual glow."""
import math
import numpy as np
from ..pool.gl import Pass, Built, line_pass, gauss_chain, shaders, bgr

ID = "energybeam"
SH = shaders(__file__)


def _bolt(r, a, b, n, jit):
    pts = [np.array(a, np.float32), np.array(b, np.float32)]
    for _ in range(n):
        new = [pts[0]]
        for i in range(len(pts) - 1):
            m = (pts[i] + pts[i + 1]) * 0.5
            d = pts[i + 1] - pts[i]
            ln = float(np.linalg.norm(d))
            nrm = np.array([-d[1], d[0]], np.float32) / (ln + 1e-6)
            new += [m + nrm * float(r.normal(0, jit * ln * 0.35)), pts[i + 1]]
        pts = new
    return np.array(pts, np.float32)


def build(p, c, w, h, opaque):
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * float(p["rate"])) * 104729) & 0xFFFFFFFF)
    a = (w * float(p["x1"]) / 100.0, h * float(p["y1"]) / 100.0)
    b = (w * float(p["x2"]) / 100.0, h * float(p["y2"]) / 100.0)
    th = max(1, int(max(1.0, float(p["thick"]) * c.k)))
    segs = []
    for k in range(int(p["bolts"])):
        pts = _bolt(r, a, b, 6, float(p["wobble"]) / 100.0 * (0.6 + 0.6 * k))
        val = 1.0 if k == 0 else 0.6
        hw = (th if k == 0 else max(1, th // 2)) * 0.5
        blk = np.empty((len(pts) - 1, 8), np.float32)
        blk[:, 0] = pts[:-1, 0] + 0.5; blk[:, 1] = pts[:-1, 1] + 0.5
        blk[:, 2] = pts[1:, 0] + 0.5; blk[:, 3] = pts[1:, 1] + 0.5
        blk[:, 4:7] = val; blk[:, 7] = hw
        segs.append(blk)
    arr = np.vstack(segs)
    ps = [line_pass(arr, len(arr), out="ebcv", clear=(0.0, 0.0, 0.0, 0.0))]
    g_sc = float(p["glow"]) / 30.0 * c.k
    g1_ps, g1, _ = gauss_chain(w, h, max(0.4, 3.0 * g_sc), max(0.4, 3.0 * g_sc), src="ebcv", prefix="eb1")
    for q in g1_ps: q.dt = "f2"
    ps.extend(g1_ps)
    g2_ps, g2, _ = gauss_chain(w, h, max(0.4, 10.0 * g_sc), max(0.4, 10.0 * g_sc), src="ebcv", prefix="eb2")
    for q in g2_ps: q.dt = "f2"
    ps.extend(g2_ps)
    ps.append(Pass(SH["fin"], {"u_col": bgr(p["color"])}, {"u_in": "in", "u_c": "ebcv", "u_g1": g1, "u_g2": g2}, "main"))
    return Built(ps, alpha=True)
