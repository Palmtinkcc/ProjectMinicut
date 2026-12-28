"""Dissolve (fxpack): FBM smoke/paper dissolve with optional glowing edge."""
from ..pool.gl import Pass, Built, prog, bgr, shaders

ID = "dissolve"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    s = max(1.0, float(p["scale"]) * c.k)
    soft = float(p["soft"]) / 100.0 * 0.3 + 0.002
    t = pr * (1.0 + soft) - soft * 0.5
    ew = float(p["edge"]) / 100.0 * 0.12 + 1e-3 if float(p["edge"]) > 0.0 else 0.0
    return Built([Pass(SH["main"], {
        "u_s": s,
        "u_soft": soft,
        "u_t": t,
        "u_ew": ew,
        "u_seed": int(p["seed"]),
        "u_col": bgr(p["color"]),
    })], alpha=True)
