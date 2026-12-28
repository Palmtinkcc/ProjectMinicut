"""Galaxy: instanced spiral stars + dual Gaussian glow + glowing core."""
import math
import numpy as np
from ..pool.gl import Pass, Built, disc_pass, gauss_chain, shaders, bgr, BLEND_MODES, ALPHA_BLEND_MODES

ID = "galaxy"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    r = np.random.default_rng(int(p["seed"]))
    n = int(p["count"]) * 6
    arms = int(p["arms"])
    rad = r.random(n) ** 0.7
    arm = r.integers(0, arms, n)
    ang = rad * float(p["twist"]) * 0.2 + arm * 2.0 * math.pi / arms + r.normal(0, 0.18, n) * (1.0 - rad * 0.5) + c.lt * float(p["speed"]) * 0.3 / (0.3 + rad)
    R = min(w, h) * 0.45 * float(p["size"]) / 50.0
    cx0, cy0 = w * float(p["x"]) / 100.0, h * float(p["y"]) / 100.0
    x = cx0 + np.cos(ang) * rad * R
    y = cy0 + np.sin(ang) * rad * R * 0.55
    ok = (x >= 0) & (x < w) & (y >= 0) & (y < h)
    c0 = np.array(bgr(p["core"]), np.float32)
    c1 = np.array(bgr(p["color"]), np.float32)
    nok = int(ok.sum())
    ps = []
    if nok > 0:
        rad_ok = rad[ok]
        col = (c0[None] * (1.0 - rad_ok[:, None]) + c1[None] * rad_ok[:, None]) * (1.2 - rad_ok[:, None] * 0.6) * 0.6
        arr = np.empty((nok, 8), np.float32)
        arr[:, 0] = x[ok] + 0.5; arr[:, 1] = y[ok] + 0.5; arr[:, 2] = 0.65; arr[:, 3] = 0.0
        arr[:, 4:7] = col; arr[:, 7] = 1.0
        ps.append(disc_pass(arr, nok, out="gxcv"))
    else:
        ps.append(Pass(SH["zero"], {}, {}, "gxcv", dt="f2"))
    g1_ps, g1_tgt, _ = gauss_chain(w, h, max(0.4, 1.2 * c.k), max(0.4, 1.2 * c.k), src="gxcv", prefix="gx1")
    for q in g1_ps: q.dt = "f2"
    ps.extend(g1_ps)
    g2_ps, g2_tgt, _ = gauss_chain(w, h, max(0.4, 6.0 * c.k), max(0.4, 6.0 * c.k), src="gxcv", prefix="gx2")
    for q in g2_ps: q.dt = "f2"
    ps.extend(g2_ps)
    mode = p["mode"]
    ps.append(Pass(SH["fin"], {
        "u_c": (cx0, cy0),
        "u_r0": R * 0.12,
        "u_soft": max(1e-3, R * 0.25),
        "u_core": tuple(c0.tolist()),
        "u_mode": BLEND_MODES.get(mode, 3),
        "u_op": op,
    }, {"u_in": "in", "u_g1": g1_tgt, "u_g2": g2_tgt}, "main"))
    return Built(ps, alpha=(mode in ALPHA_BLEND_MODES))
