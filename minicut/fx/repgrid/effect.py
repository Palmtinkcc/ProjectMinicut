"""Grid repeat: mosaic of shrunken copies with optional alternating mirror."""
from ..pool.gl import Pass, Built, down_pass, shaders

ID = "repgrid"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    nx, ny = int(p["cols"]), int(p["rows"])
    gap = float(p["gap"]) / 100.0
    tw = max(1, int(w / nx * (1.0 - gap)))
    th = max(1, int(h / ny * (1.0 - gap)))
    return Built([
        down_pass("in", w, h, tw, th, "rg0"),
        Pass(SH["main"], {"u_nx": nx, "u_ny": ny, "u_tw": tw, "u_th": th, "u_mir": 1 if p["mirror"] else 0},
             {"u_sm": "rg0"}, "main"),
    ], alpha=True)
