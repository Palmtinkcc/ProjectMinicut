"""Arch / bowl vertical bend warp."""
from ..pool.gl import Pass, Built, shaders

ID = "bend"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    k = float(p["amount"]) / 100.0 * h * 0.6 * (1.0 if p["dir"] == "arch" else -1.0)
    if abs(k) < 1e-4:
        return Built([])
    return Built([Pass(SH["main"], {"u_k": k})], alpha=True)
