"""Constellation: instanced star network lines & discs with glow."""
import math
import numpy as np
from ..pool.gl import Built, disc_pass, line_pass, particle_fin_passes, bgr

ID = "constellation"


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    r = np.random.default_rng(int(p["seed"]))
    n = int(p["count"])
    ph = r.random((n, 2)) * 6.28
    t = c.lt * float(p["speed"])
    P = np.stack([
        r.random(n) * w + np.sin(t * 0.7 + ph[:, 0]) * w * 0.04,
        r.random(n) * h + np.cos(t * 0.6 + ph[:, 1]) * h * 0.04,
    ], 1).astype(np.float32)
    col = np.array(bgr(p["color"]), np.float32)
    R = w * float(p["reach"]) / 100.0 * 0.3
    dx = P[:, 0:1] - P[None, :, 0]
    dy = P[:, 1:2] - P[None, :, 1]
    dist = np.hypot(dx, dy)
    ii, jj = np.where((np.triu(np.ones((n, n), bool), 1)) & (dist < R))
    ps = []
    if len(ii) > 0:
        a = (1.0 - dist[ii, jj] / R) * 0.8
        segs = np.empty((len(ii), 8), np.float32)
        segs[:, 0] = P[ii, 0] + 0.5; segs[:, 1] = P[ii, 1] + 0.5
        segs[:, 2] = P[jj, 0] + 0.5; segs[:, 3] = P[jj, 1] + 0.5
        segs[:, 4:7] = col[None] * a[:, None]; segs[:, 7] = 0.5
        ps.append(line_pass(segs, len(segs), out="cncv", clear=(0.0, 0.0, 0.0, 0.0)))
    rad = max(1.0, float(int(max(1.0, float(p["size"]) * c.k))))
    discs = np.empty((n, 8), np.float32)
    discs[:, 0] = P[:, 0] + 0.5; discs[:, 1] = P[:, 1] + 0.5; discs[:, 2] = rad; discs[:, 3] = 0.0
    discs[:, 4:7] = col; discs[:, 7] = 1.0
    ps.append(disc_pass(discs, n, out="cncv", clear=None if ps else (0.0, 0.0, 0.0, 0.0)))
    ps.extend(particle_fin_passes(w, h, c.k, "cncv", 3.0, p["mode"], op, prefix="cng"))
    return Built(ps, alpha=(p["mode"] in ("behind", "replace", "add", "screen")))
