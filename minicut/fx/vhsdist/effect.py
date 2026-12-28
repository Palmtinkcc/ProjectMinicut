"""VHS distortion: wobbling lines, tracking band, lower-edge tear and red channel bleed."""
import math
import numpy as np
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "vhsdist"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    t = c.lt * float(p["speed"])
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * 25.0) * 104729) & 0xFFFFFFFF)
    use_rn = 1 if h <= 512 else 0
    rn = r.normal(0.6, 0.5, h).astype(np.float32).tolist() + [0.0] * max(0, 512 - h) if use_rn else [0.0] * 512
    ps = [Pass(SH["shift"], {
        "u_a": a,
        "u_t": t,
        "u_k": c.k,
        "u_bw": float(p["band"]) / 100.0 * 0.12 + 1e-3,
        "u_pos": (t * 0.17) % 1.0,
        "u_use_rn": use_rn,
        "u_seed": (int(p["seed"]) * 7919 + int(c.lt * 25.0) * 104729) & 0x7FFFFFFF,
        "u_rn": tuple(rn[:512]),
    }, {"u_in": "in"}, "vd0")]
    rsig = max(0.5, 3.0 * c.k * a)
    g_ps, g_tgt, _ = gauss_chain(w, h, rsig, rsig, src="vd0", prefix="vdr", shrink=(rsig > 10.0))
    ps.extend(g_ps)
    ps.append(Pass(SH["fin"], {}, {"u_in": "vd0", "u_rb": g_tgt}, "main"))
    return Built(ps)
