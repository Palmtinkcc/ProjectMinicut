"""3D particles: instanced perspective fly-through spheres with glow."""
import numpy as np
from ..pool.gl import Built, disc_pass, particle_fin_passes, bgr

ID = "part3d"


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    r = np.random.default_rng(int(p["seed"]))
    n = int(p["count"])
    P = r.uniform(-1, 1, (n, 3))
    t = c.lt * float(p["speed"]) * 0.25
    z = (P[:, 2] * 0.5 + 0.5 - t) % 1.0
    zz = 0.15 + z * 2.0
    sx = w / 2.0 + P[:, 0] / zz * w * 0.45 * 0.5
    sy = h / 2.0 + P[:, 1] / zz * h * 0.45 * 0.5
    f = np.clip(1.0 - z, 0.0, 1.0)
    rad = np.maximum(1.0, np.floor(np.maximum(1.0, float(p["size"]) * c.k) * (0.3 + 1.2 * f)))
    vis = (sx > -rad) & (sx < w + rad) & (sy > -rad) & (sy < h + rad)
    col = np.array(bgr(p["color"]), np.float32)
    nv = int(vis.sum())
    if nv == 0:
        return Built([])
    arr = np.empty((nv, 8), np.float32)
    arr[:, 0] = sx[vis] + 0.5; arr[:, 1] = sy[vis] + 0.5; arr[:, 2] = rad[vis]; arr[:, 3] = 0.0
    arr[:, 4:7] = col[None] * (0.2 + 0.8 * f[vis, None]); arr[:, 7] = 1.0
    ps = [disc_pass(arr, nv, out="p3cv")] + particle_fin_passes(w, h, c.k, "p3cv", 3.0, p["mode"], op, prefix="p3g")
    return Built(ps, alpha=(p["mode"] in ("behind", "replace", "add", "screen")))
