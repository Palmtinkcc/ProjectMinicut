"""Bokeh parallax: instanced glowing defocus discs drifting at depth-dependent speeds."""
import math
import numpy as np
from ..pool.gl import Pass, Built, disc_pass, gauss_chain, shaders, bgr, BLEND_MODES, ALPHA_BLEND_MODES

ID = "bokeh"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    r = np.random.default_rng(int(p["seed"]))
    t = c.lt * float(p["speed"])
    cols = [np.array(bgr(p["color"]), np.float32), np.array(bgr(p["color2"]), np.float32)]
    sz = max(1.0, float(p["size"]) * c.k)
    n = int(p["count"])
    rows = []
    for i in range(n):
        dep = float(r.random())
        rad = max(2.0, float(int(sz * (0.5 + dep * 1.6))))
        x = (float(r.random()) * w + t * w * 0.04 * (0.3 + dep) + math.sin(t + float(r.random()) * 6.0) * w * 0.02) % (w + 2.0 * rad) - rad
        y = (float(r.random()) * h - t * h * 0.02 * (0.3 + dep)) % (h + 2.0 * rad) - rad
        col = cols[i % 2] * (0.25 + 0.5 * dep) * (0.5 + 0.5 * math.sin(t * 1.5 + i))
        rows.append([x + 0.5, y + 0.5, rad, 0.0, col[0], col[1], col[2], 1.0])
    arr = np.array(rows, np.float32)
    ps = [disc_pass(arr, n, out="bkcv")]
    sig = max(0.4, 1.5 * c.k)
    g_ps, g_tgt, _ = gauss_chain(w, h, sig, sig, src="bkcv", prefix="bkg")
    for q in g_ps:
        q.dt = "f2"
    ps.extend(g_ps)
    mode = p["mode"]
    ps.append(Pass(SH["fin"], {"u_mode": BLEND_MODES.get(mode, 4), "u_op": op}, {"u_in": "in", "u_bl": g_tgt}, "main"))
    return Built(ps, alpha=(mode in ALPHA_BLEND_MODES))
