"""Rain drop: sliding window droplets with upside-down lens refraction and specular highlight."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "raindrop"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    r = np.random.default_rng(int(p["seed"]))
    n = int(p["count"])
    t = c.lt * float(p["speed"])
    sz = max(1.0, float(p["size"]) * c.k)
    pxs, pys, rads = [], [], []
    for _ in range(n):
        rad = sz * float(r.uniform(0.5, 1.3))
        px = float(r.random()) * w
        py0 = float(r.random()) * h
        slide = (t * float(r.uniform(0.0, 14.0)) * c.k) % (h + rad * 4.0)
        py = (py0 + slide) % (h + 2.0 * rad) - rad
        pxs.append(px); pys.append(py); rads.append(rad)
    pad = 150 - n
    return Built([Pass(SH["main"], {
        "u_n": n,
        "u_rf": (0.4 + 0.6 * float(p["refract"]) / 100.0) * 1.4,
        "u_px": tuple(pxs) + (0.0,) * pad,
        "u_py": tuple(pys) + (0.0,) * pad,
        "u_rad": tuple(rads) + (1.0,) * pad,
    })])
