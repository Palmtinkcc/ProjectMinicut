"""Pixel glitch: random rectangular patches turned into coarse pixel blocks."""
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "pixelglitch"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0xFFFFFFFF)
    boxes = []
    for _ in range(int(2 + a * 14)):
        bw = int(w * r.uniform(0.08, 0.5))
        bh = int(h * r.uniform(0.05, 0.3))
        x0 = int(r.integers(0, max(1, w - bw)))
        y0 = int(r.integers(0, max(1, h - bh)))
        s = max(1.0, float(r.integers(4, 40)) * c.k)
        if bw > 0 and bh > 0:
            boxes.append((x0, y0, bw, bh, s))
    if not boxes:
        return Built([])
    ps = []
    cur = "in"
    for i, (x0, y0, bw, bh, s) in enumerate(boxes):
        sw = max(1, int(bw / s))
        sh = max(1, int(bh / s))
        tgt = "main" if i == len(boxes) - 1 else ("pg%d" % i)
        ps.append(Pass(SH["box"], {
            "u_box": (x0, y0, x0 + bw, y0 + bh),
            "u_sm": (sw, sh),
        }, {"u_in": cur}, tgt))
        cur = tgt
    return Built(ps)
