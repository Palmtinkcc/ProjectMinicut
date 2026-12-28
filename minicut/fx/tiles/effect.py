"""Square or hexagon mosaic tiles with optional dark grout."""
from ..pool.gl import Pass, Built, shaders

ID = "tiles"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    s = max(1.0, float(p["size"]) * c.k)
    return Built([Pass(SH["main"], {"u_hex": 0 if p["shape"] == "square" else 1, "u_s": s, "u_gap": float(p["gap"]) / 100.0})])
