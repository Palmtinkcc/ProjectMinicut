"""Psykostripes: wavy rainbow stripes that flow over the picture."""
import math
from ..pool.gl import Pass, Built, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "psykostripes"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    x0, y0, x1, y1 = getattr(c, "inner", None) or (0, 0, w, h)
    rh = max(1.0, float(y1 - y0))
    a = math.radians(float(p["angle"]))
    mode = p["mode"]
    return Built([Pass(SH["main"], {
        "u_rh": rh,
        "u_t": float(c.lt) * float(p["speed"]),
        "u_dir": (math.cos(a), math.sin(a)),
        "u_wave": float(p["wave"]) / 50.0,
        "u_freq": 60.0 / max(3.0, float(p["size"])),
        "u_hue": float(p["hue"]) / 360.0,
        "u_mode": BLEND_MODES.get(mode, 0),
        "u_op": op,
    })], alpha=(mode in ALPHA_BLEND_MODES))
