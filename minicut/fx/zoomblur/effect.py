import math
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "zoomblur"
SH = shaders(__file__)



def build(p, c, w, h, opaque):
    n = int(p["steps"])
    if getattr(c, "fast", False): n = max(6, n // 2)
    n = min(40, max(2, n))
    cx, cy = w * float(p["cx"]) / 100.0, h * float(p["cy"]) / 100.0
    m = []
    for i in range(n):
        r, sc = 0.0, 1 + float(p["amount"]) / 100.0 * (i / (n - 1) - 0.5 * (0 if p["onesided"] else 1))
        a, b = sc * math.cos(r), sc * math.sin(r)      # cv2.getRotationMatrix2D, then inverted (destination -> source)
        M = np.array([[a, b, (1 - a) * cx - b * cy], [-b, a, b * cx + (1 - a) * cy], [0, 0, 1]], np.float64)
        m += np.linalg.pinv(M)[:2].ravel().tolist()
    return Built([Pass(SH["main"], {"u_n": n, "u_m": tuple(m) + (0.0,) * (240 - len(m))})], alpha=True)
