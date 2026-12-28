import math
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "wobbleskew"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    t = c.lt * float(p["speed"]) * 2 * math.pi
    k = math.sin(t) * float(p["amount"]) / 100.0 * 0.35
    M = np.array([[1, k, -k * h / 2], [math.sin(t + 1) * float(p["amount"]) / 100.0 * 0.08, 1, 0], [0, 0, 1]], np.float64)
    I = np.linalg.pinv(M)
    return Built([Pass(SH["main"], {"u_a": tuple(I[0].tolist()), "u_b": tuple(I[1].tolist())})], alpha=True)
