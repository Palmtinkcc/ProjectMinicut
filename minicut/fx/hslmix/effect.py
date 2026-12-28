"""HSL Mixer: per-color-band hue, saturation and lightness adjustment."""
from ..pool.gl import Pass, Built, shaders

ID = "hslmix"
SH = shaders(__file__)
_BANDS = ("red", "yellow", "green", "cyan", "blue", "magenta")


def build(p, c, w, h, opaque):
    vals = [(float(p[k + "_h"]) / 360.0, float(p[k + "_s"]) / 100.0, float(p[k + "_l"]) / 100.0) for k in _BANDS]
    if all(v == (0.0, 0.0, 0.0) for v in vals):
        return Built([])
    u = {"u_b%d" % i: vals[i] for i in range(6)}
    return Built([Pass(SH["main"], u)])
