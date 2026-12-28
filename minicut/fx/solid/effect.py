"""Solid color fill with all blend modes (over, behind, replace, add, screen, multiply, overlay)."""
from ..pool.gl import Pass, Built, shaders, bgr, BLEND_MODES, ALPHA_BLEND_MODES

ID = "solid"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    mode = p["mode"]
    return Built(
        [Pass(SH["main"], {"u_col": bgr(p["color"]), "u_mode": BLEND_MODES.get(mode, 0), "u_op": op})],
        alpha=(mode in ALPHA_BLEND_MODES),
    )
