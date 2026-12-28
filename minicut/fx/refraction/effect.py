"""Refraction warp: FBM heightmap -> Gaussian smooth -> gradient -> RGB chromatic refraction."""
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "refraction"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    k = float(p["strength"]) * float(c.k) * 60.0
    if abs(k) < 1e-5:
        return Built([])
    s = max(1.0, float(p["size"]) * float(c.k))
    passes = [Pass(SH["noise"], {
        "u_s": s,
        "u_t": float(c.lt) * float(p["speed"]),
        "u_seed": int(p["seed"]),
    }, {"u_in": "in"}, "rf_nz", dt="f2")]
    g_passes, cur, _ = gauss_chain(w, h, 1.2, 1.2, src="rf_nz", prefix="rf_b", shrink=False)
    for gp in g_passes:
        gp.dt = "f2"
    passes.extend(g_passes)
    passes.append(Pass(SH["main"], {
        "u_k": k,
        "u_sp": float(p["dispersion"]) / 10.0,
    }, {"u_in": "in", "u_nz": cur}, "main"))
    return Built(passes, alpha=False)
