"""Cartoon outline: bilateral-filtered quantized colors + dilated Sobel ink outlines."""
from ..pool.gl import Pass, Built, gauss_chain, edges_passes, dilate_passes, bgr, shaders

ID = "cartoon"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    ps = []
    if c.fast:
        g_ps, sm_tgt, _ = gauss_chain(w, h, 1.5, 1.5, src="in", prefix="ctb")
        ps.extend(g_ps)
    else:
        ps.append(Pass(SH["bilat"], {}, {"u_in": "in"}, "ctsm"))
        sm_tgt = "ctsm"
    ps.extend(edges_passes(w, h, 1.0, c.k, src="in", prefix="cte", out="ct_e"))
    lo = 0.12 + (1.0 - float(p["detail"]) / 100.0) * 0.5
    ps.append(Pass(SH["line"], {"u_lo": lo, "u_hi": lo + 0.08}, {"u_in": "ct_e"}, "ct_l", dt="f2"))
    ltgt = "ct_l"
    wd = float(p["width"])
    if wd > 1.0:
        dr = int(max(1.0, wd * c.k) // 2)
        if dr > 16:
            return None
        d_ps, ltgt = dilate_passes(ltgt, dr, prefix="ctd")
        ps.extend(d_ps)
    ps.append(Pass(SH["fin"], {
        "u_lv": float(int(p["levels"])),
        "u_bst": 1.0 + float(p["boost"]) / 100.0,
        "u_col": bgr(p["color"]),
    }, {"u_in": "in", "u_sm": sm_tgt, "u_ln": ltgt}, "main"))
    return Built(ps)
