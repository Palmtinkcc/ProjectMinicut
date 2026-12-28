"""Heat map: thermal / viridis / cool false-color FBM visualization."""
from ..pool.gl import Pass, Built, shaders, BLEND_MODES, ALPHA_BLEND_MODES

ID = "heatmap"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    mode = p["mode"]
    return Built([Pass(SH["main"], {
        "u_s": max(1.0, float(p["scale"]) * c.k) * 2.0,
        "u_t": c.lt * float(p["speed"]),
        "u_con": 1.0 + float(p["contrast"]) / 50.0,
        "u_pal": {"thermal": 0, "viridis": 1, "cool": 2}.get(p["palette"], 0),
        "u_seed": int(p["seed"]),
        "u_mode": BLEND_MODES.get(mode, 2),
        "u_op": op,
    })], alpha=(mode in ALPHA_BLEND_MODES))
