"""Fireworks particle: instanced rockets & sparks with Gaussian glow."""
import math
import numpy as np
from ..pool.gl import Built, disc_pass, particle_fin_passes, bgr
from ...render.fxpack.kit import hsv_bgr

ID = "fireworks"


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    col0 = np.array(bgr(p["color"]), np.float32)
    n_bursts = int(p["bursts"])
    cnt = int(p["count"])
    t = c.lt * float(p["speed"])
    sz = max(1.0, float(int(max(1.0, float(p["size"]) * 0.5 * c.k))))
    rk_rad = max(1.0, float(int(max(1.0, 2.0 * c.k))))
    inst = []
    for b in range(n_bursts):
        r = np.random.default_rng(int(p["seed"]) * 100 + b)
        per = float(r.uniform(1.6, 2.6))
        cyc = int((t + b * 0.7) // per)
        ph = ((t + b * 0.7) % per) / per
        rr = np.random.default_rng(int(p["seed"]) * 100 + b * 7 + cyc)
        cx = float(rr.uniform(0.2, 0.8)) * w
        cy = float(rr.uniform(0.2, 0.55)) * h
        hue = float(rr.random())
        col = hsv_bgr(hue, 0.5, 1.0) * 0.7 + col0 * 0.3 if p["rainbow"] else col0
        ang = rr.random(cnt) * 6.28
        spd = rr.uniform(0.4, 1.0, cnt) * h * 0.4
        if ph < 0.18:
            ry = h - (h - cy) * ph / 0.18
            inst.append([cx + 0.5, ry + 0.5, rk_rad, 0.0, 1.0, 1.0, 1.0, 1.0])
        else:
            u = (ph - 0.18) / 0.82
            fade = (1.0 - u) ** 1.5
            xs = cx + np.cos(ang) * spd * (u ** 0.6) + 0.5
            ys = cy + np.sin(ang) * spd * (u ** 0.6) + u * u * h * 0.25 + 0.5
            cf = col * fade
            blk = np.empty((cnt, 8), np.float32)
            blk[:, 0] = xs; blk[:, 1] = ys; blk[:, 2] = sz; blk[:, 3] = 0.0
            blk[:, 4:7] = cf; blk[:, 7] = 1.0
            inst.append(blk)
    if not inst:
        return Built([])
    arr = np.vstack([np.atleast_2d(np.asarray(x, np.float32)) for x in inst])
    ps = [disc_pass(arr, len(arr), out="fwcv")] + particle_fin_passes(w, h, c.k, "fwcv", 4.0, p["mode"], op, prefix="fwg")
    return Built(ps, alpha=(p["mode"] in ("behind", "replace", "add", "screen")))
