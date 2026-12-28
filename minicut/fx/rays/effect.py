"""Rays (god rays): bright pixels extracted and radially accumulated from a center."""
from ..pool.gl import Pass, Built, bgr, shaders

ID = "rays"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"])
    if amt <= 0.0:
        return Built([])
    n = 8 if c.fast else 16
    return Built([
        Pass(SH["prep"], {"u_thr": float(p["threshold"]) / 100.0}, {"u_in": "in"}, "ry0", dt="f2"),
        Pass(SH["acc"], {
            "u_n": n,
            "u_c": (w * float(p["cx"]) / 100.0, h * float(p["cy"]) / 100.0),
            "u_ln": float(p["length"]) / 100.0,
            "u_gain": amt / 25.0,
            "u_col": bgr(p["color"]),
        }, {"u_in": "in", "u_br": "ry0"}, "main"),
    ], alpha=True)
