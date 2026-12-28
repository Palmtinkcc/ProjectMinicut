"""Normal map: luminance heightfield -> Sobel surface normal RGB map."""
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "normalmap"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    if a <= 0.0:
        return Built([])
    ps = [Pass(SH["lum"], {}, {"u_in": "in"}, "nm0", dt="f2")]
    cur = "nm0"
    bsig = float(p["blur"]) * c.k * 0.5
    if bsig >= 0.35:
        g_ps, cur, _ = gauss_chain(w, h, bsig, bsig, src=cur, prefix="nmb", shrink=False)
        for q in g_ps:
            q.dt = "f2"
        ps.extend(g_ps)
    ps.append(Pass(SH["main"], {
        "u_str": float(p["strength"]) / 4.0,
        "u_flip": -1.0 if p["flip"] else 1.0,
        "u_a": a,
    }, {"u_in": "in", "u_h": cur}, "main"))
    return Built(ps)
