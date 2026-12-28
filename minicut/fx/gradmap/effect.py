"""Three-stop gradient map (shadows, midtones, highlights)."""
from ..pool.gl import Pass, Built, shaders, bgr

ID = "gradmap"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    if a <= 0.0:
        return Built([])
    return Built([Pass(SH["main"], {"u_sh": bgr(p["shadow"]), "u_mid": bgr(p["mid"]), "u_hi": bgr(p["high"]), "u_a": a})])
