"""Cinema letterbox / pillarbox bars with soft edge or alpha cut."""
import math
from ..pool.gl import Pass, Built, shaders, bgr, prog

ID = "blackbar"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    sig = max(0.4, float(p["soft"]) * c.k * 0.3)
    rad = min(64, max(1, int(math.ceil(sig * 3.0))))
    cut = 1 if p["cut"] else 0
    return Built([Pass(SH["main"], {
        "u_pr": pr,
        "u_sig": sig,
        "u_rad": rad,
        "u_horiz": 1 if p["dir"] == "horizontal" else 0,
        "u_cut": cut,
        "u_col": bgr(p["color"]),
    })], alpha=(cut == 1))
