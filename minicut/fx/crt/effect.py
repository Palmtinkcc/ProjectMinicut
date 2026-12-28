"""CRT emulator: barrel curve, scanlines, RGB phosphor triad, bloom, vignette and flicker."""
import math
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "crt"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    curve = float(p["curve"]) / 100.0 * 0.25
    sp = max(1.0, 3.0 * c.k)
    lines = float(p["lines"]) / 100.0
    mask = float(p["mask"]) / 100.0
    bloom = float(p["bloom"]) / 100.0
    vig = float(p["vignette"]) / 100.0
    flick = 1.0 - 0.04 * (0.5 + 0.5 * math.sin(c.lt * 60.0)) * float(p["flicker"]) / 100.0
    u_base = {"u_c": curve, "u_sp": sp, "u_lines": lines, "u_mask": mask}
    u_fin = {"u_bloom": bloom * 1.5, "u_vig": vig * 1.2, "u_flick": flick}
    if bloom <= 0.0:
        return Built([Pass(SH["direct"], {**u_base, **u_fin})], alpha=True)
    ps = [
        Pass(SH["warp"], u_base, {"u_in": "in"}, "c0", dt="f2"),
        Pass(SH["bpre"], {}, {"u_in": "c0"}, "c1", dt="f2"),
    ]
    g_ps, g_tgt, _ = gauss_chain(w, h, max(0.4, 6.0 * c.k), max(0.4, 6.0 * c.k), src="c1", prefix="cb")
    for q in g_ps:
        q.dt = "f2"
    ps.extend(g_ps)
    ps.append(Pass(SH["fin"], u_fin, {"u_in": "c0", "u_bl": g_tgt}, "main"))
    return Built(ps, alpha=True)
