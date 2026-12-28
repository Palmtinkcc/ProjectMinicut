"""Vignette Pro: ellipse or rounded-square frame with offset center, feather and multiply/over blend."""
from ..pool.gl import Pass, Built, shaders, bgr

ID = "vignettepro"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    st = float(p["strength"]) / 100.0
    if st <= 0.0:
        return Built([])
    return Built([Pass(SH["main"], {
        "u_sz": float(p["size"]) / 100.0,
        "u_ft": float(p["feather"]) / 100.0,
        "u_rd": float(p["round"]) / 100.0,
        "u_rect": 1 if p["shape"] == "rect" else 0,
        "u_c": (float(p["cx"]) / 100.0, float(p["cy"]) / 100.0),
        "u_str": st,
        "u_col": bgr(p["color"]),
        "u_mul": 1 if p["multiply"] else 0,
    })])
