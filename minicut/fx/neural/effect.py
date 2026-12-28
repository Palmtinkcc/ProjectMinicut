"""Neural activity fade: instanced neuron nodes & pulsing signal connections with dual glow."""
import numpy as np
from ..pool.gl import Pass, Built, disc_pass, line_pass, gauss_chain, shaders, bgr, BLEND_MODES, ALPHA_BLEND_MODES

ID = "neural"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    r = np.random.default_rng(int(p["seed"]))
    n = int(p["count"])
    P = np.stack([r.random(n) * w, r.random(n) * h], 1)
    ph = r.random(n) * 6.28
    t = c.lt * float(p["speed"])
    P = (P + np.stack([np.sin(t * 0.5 + ph) * w * 0.03, np.cos(t * 0.4 + ph * 1.3) * h * 0.03], 1)).astype(np.float32)
    R = w * float(p["reach"]) / 100.0 * 0.4
    dx = P[:, 0:1] - P[None, :, 0]
    dy = P[:, 1:2] - P[None, :, 1]
    dist = np.hypot(dx, dy)
    ii, jj = np.where((np.triu(np.ones((n, n), bool), 1)) & (dist < R))
    ps = []
    if len(ii) > 0:
        pulse = 0.5 + 0.5 * np.sin(t * 2.5 + ph[ii] + ph[jj])
        a = (1.0 - dist[ii, jj] / R) * pulse
        segs = np.empty((len(ii), 8), np.float32)
        segs[:, 0] = P[ii, 0] + 0.5; segs[:, 1] = P[ii, 1] + 0.5
        segs[:, 2] = P[jj, 0] + 0.5; segs[:, 3] = P[jj, 1] + 0.5
        segs[:, 4] = a; segs[:, 5] = a; segs[:, 6] = a; segs[:, 7] = max(0.5, float(int(max(1.0, c.k))) * 0.5)
        ps.append(line_pass(segs, len(segs), out="nrl", clear=(0.0, 0.0, 0.0, 0.0)))
    else:
        ps.append(Pass(SH["zero"], {}, {}, "nrl", dt="f2"))
    rad = max(2.0, float(int(max(1.0, 3.0 * c.k))))
    na = (0.5 + 0.5 * np.sin(t * 2.0 + ph)).astype(np.float32)
    discs = np.empty((n, 8), np.float32)
    discs[:, 0] = P[:, 0] + 0.5; discs[:, 1] = P[:, 1] + 0.5; discs[:, 2] = rad; discs[:, 3] = 0.0
    discs[:, 4] = na; discs[:, 5] = na; discs[:, 6] = na; discs[:, 7] = 1.0
    ps.append(disc_pass(discs, n, out="nrn"))
    gl_n_ps, gl_n, _ = gauss_chain(w, h, max(0.4, 5.0 * c.k), max(0.4, 5.0 * c.k), src="nrn", prefix="nrgn")
    for q in gl_n_ps: q.dt = "f2"
    ps.extend(gl_n_ps)
    gl_l_ps, gl_l, _ = gauss_chain(w, h, max(0.4, 2.0 * c.k), max(0.4, 2.0 * c.k), src="nrl", prefix="nrgl")
    for q in gl_l_ps: q.dt = "f2"
    ps.extend(gl_l_ps)
    mode = p["mode"]
    ps.append(Pass(SH["fin"], {
        "u_c1": bgr(p["c1"]),
        "u_c2": bgr(p["c2"]),
        "u_mode": BLEND_MODES.get(mode, 2),
        "u_op": op,
    }, {"u_in": "in", "u_l": "nrl", "u_n": "nrn", "u_gln": gl_n, "u_gll": gl_l}, "main"))
    return Built(ps, alpha=(mode in ALPHA_BLEND_MODES))
