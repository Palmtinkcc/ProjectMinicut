"""Random pattern: exact bit-packed random cell invert / channel-swap / roll."""
import math
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "randompattern"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    s = max(1.0, float(p["cell"]) * c.k)
    gh, gw = int(math.ceil(h / s)), int(math.ceil(w / s))
    if gh * gw > 4096:
        return None
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0xFFFFFFFF)
    pat = p["pattern"]
    if pat == "stripes":
        grid = np.repeat((r.random((1, gw)) < a * 0.6), gh, 0)
    elif pat == "rows":
        grid = np.repeat((r.random((gh, 1)) < a * 0.6), gw, 1)
    else:
        grid = (r.random((gh, gw)) < a * 0.6)
    k = int(r.integers(0, 3))
    sh = int(r.normal(0, w * 0.06)) if k == 2 else 0
    packed = np.packbits(grid.ravel().astype(np.uint8), bitorder="little")
    pad = (-len(packed)) % 4
    if pad:
        packed = np.concatenate([packed, np.zeros(pad, np.uint8)])
    words = np.frombuffer(packed.tobytes(), dtype="<u4").tolist()
    words += [0] * (128 - len(words))
    rw, rh = int(gw * s) + 1, int(gh * s) + 1
    return Built([Pass(SH["main"], {"u_gw": gw, "u_gh": gh, "u_rw": float(rw), "u_rh": float(rh), "u_k": k, "u_sh": sh, "u_bits": tuple(words)})])
