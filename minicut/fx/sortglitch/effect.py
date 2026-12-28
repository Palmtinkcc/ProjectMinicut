"""Sort glitch: random pixel-sorted bands using segmented bitonic sort."""
import numpy as np
from ..pool.gl import Built
from ..pool.sort import sort_band_passes

ID = "sortglitch"


def build(p, c, w, h, opaque):
    a = float(p["amount"]) / 100.0
    r = np.random.default_rng((int(p["seed"]) * 7919 + int(c.lt * float(p["speed"])) * 104729) & 0xFFFFFFFF)
    vert = p["direction"] == "vertical"
    n = w if vert else h
    nbands = int(1 + a * 8)
    ps = []
    cur = "in"
    bands = []
    for _ in range(nbands):
        s0 = int(r.integers(0, n))
        s1 = min(n, s0 + int(n * float(r.uniform(0.03, 0.25))))
        lo = float(r.uniform(0.0, 0.5))
        hi = min(1.0, lo + float(r.uniform(0.2, 0.7)))
        key = ("lum", "hue", "red")[int(r.integers(0, 3))]
        rev = bool(r.integers(0, 2))
        if s1 > s0:
            bands.append((s0, s1, lo, hi, key, rev))
    if not bands:
        return Built([])
    for i, (s0, s1, lo, hi, key, rev) in enumerate(bands):
        out = "main" if i == len(bands) - 1 else ("sg%d" % i)
        ps.extend(sort_band_passes(cur, out, w, h, s0, s1, lo, hi, key, rev, vert, prefix="sg%d" % i))
        cur = out
    return Built(ps)
