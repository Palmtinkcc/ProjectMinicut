"""Copy background: replaces layer pixels with the composited backdrop masked by layer alpha."""
from ..pool.gl import Pass, Built, shaders

ID = "copy_background"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    fill = float(p["fill"]) / 100.0
    if fill >= 1.0:
        return Built([])
    return Built([Pass(SH["main"], {"u_fill": fill}, {"u_in": "in", "u_bg": "bg"}, "main")])
