"""Hue shift with time cycling and saturation."""
from ..pool.gl import Pass, Built, shaders

ID = "hueshift"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    hu = float(p["hue"]) + float(p["cycle"]) * c.lt
    sat = float(p["saturation"])
    if abs(hu % 360.0) < 0.01 and sat == 0.0:
        return Built([])
    return Built([Pass(SH["main"], {"u_hu": hu, "u_sa": 1.0 + sat / 100.0})])
