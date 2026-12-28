"""Fractal texture: Julia or Mandelbrot smooth escape-time fractal."""
import math
from ..pool.gl import Pass, Built, bgr, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "fractal"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    f = 0.5 if c.fast else 1.0
    sc = min(1.0, 320.0 / float(w)) * f
    sw = max(32, int(w * sc))
    sh = max(32, int(h * sc))
    t = c.lt * float(p["speed"])
    ang = t * 0.4 + 0.8
    r = 0.74 * (0.8 + 0.2 * float(p["shape"]) / 100.0)
    mode = p["mode"]
    return Built([
        Pass(SH["gen"], {
            "u_julia": 1 if p["kind"] == "julia" else 0,
            "u_zoom": 1.6 / (1.0 + float(p["zoom"]) / 30.0),
            "u_it": int(p["detail"]),
            "u_jc": (r * math.cos(ang), r * math.sin(ang)),
            "u_sh": float(p["shift"]) / 10.0,
            "u_c1": bgr(p["c1"]),
            "u_c2": bgr(p["c2"]),
            "u_c3": bgr(p["c3"]),
        }, {}, "fr0", size=(sw, sh)),
        Pass(SH["fin"], {"u_mode": BLEND_MODES.get(mode, 2), "u_op": op}, {"u_in": "in", "u_fr": "fr0"}, "main"),
    ], alpha=(mode in ALPHA_BLEND_MODES))
