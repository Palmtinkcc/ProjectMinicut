"""Signal loss: periodic roll, row tearing, static and desaturation."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "signal"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    cyc = (c.lt * float(p["rate"])) % 1.0
    burst = max(0.0, min(1.0, (0.35 - cyc) / 0.35)) * a
    if burst <= 0.01:
        return Built([])
    if h > 512:
        return None
    seed_i = (int(p["seed"]) * 7919 + int(c.lt * 8.0) * 104729) & 0xFFFFFFFF
    r = np.random.default_rng(seed_i)
    off = int(r.normal(0, h * 0.2 * burst))
    sh = r.normal(0, w * 0.05 * burst, h).astype(np.float32).tolist() + [0.0] * (512 - h)
    return Built([Pass(SH["main"], {
        "u_off": off,
        "u_burst": burst,
        "u_seed": seed_i & 0x7FFFFFFF,
        "u_sh": tuple(sh),
    })])
