"""Polar coordinates: rectangular <-> polar wrap around a center."""
from ..pool.gl import Pass, Built, shaders

ID = "polar"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    to_pol = 1 if p["dir"] == "to_polar" else 0
    return Built([Pass(SH["main"], {"u_to": to_pol, "u_c": (w * float(p["cx"]) / 100.0, h * float(p["cy"]) / 100.0)})])
