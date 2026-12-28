"""TV / CRT horizontal scanlines with optional rolling speed."""
from ..pool.gl import Pass, Built, shaders

ID = "scanline"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    inten = float(p["intensity"]) / 100.0
    if inten <= 0.0:
        return Built([])
    sp = max(1.0, float(p["spacing"]) * c.k)
    return Built([Pass(SH["main"], {
        "u_sp": sp,
        "u_roll": c.lt * float(p["roll"]),
        "u_thick": max(0.05, float(p["thickness"]) / 100.0),
        "u_int": inten,
    })])
