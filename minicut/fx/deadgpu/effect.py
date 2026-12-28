"""Dead GPU glitch: artifact tiles (copy, channel swap, solid color, scanline invert, row repeat) + stretched columns."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "deadgpu"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    if a <= 0.0:
        return Built([])
    t = max(1, int(max(1.0, float(p["tile"]) * float(c.k))))
    sd = (int(p["seed"]) * 7919 + int(float(c.lt) * float(p["speed"])) * 104729) & 0x7FFFFFFF
    passes = [Pass(SH["tiles"], {
        "u_a": a,
        "u_t": t,
        "u_seed": sd,
    }, {"u_in": "in"}, "dg_t" if a > 0.3 else "main")]
    if a > 0.3:
        r = np.random.default_rng((int(p["seed"]) * 7919 + int(float(c.lt) * float(p["speed"])) * 104729) & 0xFFFFFFFF)
        n_cols = min(16, int(a * 6))
        cols = []
        for _ in range(n_cols):
            x = int(r.integers(0, max(1, w)))
            ww = int(r.integers(1, max(2, w // 40)))
            cols.append((float(x), float(x + ww)))
        while len(cols) < 16:
            cols.append((0.0, 0.0))
        passes.append(Pass(SH["cols"], {
            "u_n": n_cols,
            "u_cols": tuple(cols),
        }, {"u_in": "dg_t"}, "main"))
    return Built(passes, alpha=False)
