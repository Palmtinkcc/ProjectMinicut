"""Wind / curtain sway fixed at top or bottom."""
import math
from ..pool.gl import Pass, Built, shaders

ID = "sway"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    amt = float(p["amount"]) * c.k
    if abs(amt) < 1e-4:
        return Built([])
    t = c.lt * float(p["speed"]) * 2.0 * math.pi
    return Built([Pass(SH["main"], {"u_amt": amt, "u_t": t, "u_bend": float(p["bend"]), "u_bot": 1 if p["anchor"] == "bottom" else 0})])
