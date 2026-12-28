from ..pool.gl import Pass, Built, shaders, bgr, BLEND_MODES

ID = "cosweb"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    x0, y0, x1, y1 = getattr(c, "inner", None) or (0, 0, w, h)      # the media (the whole picture unless it spills)
    s = max(1.0, float(p["scale"]) * c.k) * 2.0
    return Built([Pass(SH["main"], {"u_t": c.lt * float(p["speed"]), "u_c1": bgr(p["c1"]), "u_c2": bgr(p["c2"]),
                                    "u_mode": BLEND_MODES[p["mode"]], "u_op": float(p["opacity"]) / 100.0, "u_k": 130.0 / max(5.0, float(p["scale"])), "u_width": float(p["width"]), "u_mh": float(y1 - y0)})], alpha=True)
