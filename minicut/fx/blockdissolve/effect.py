"""Block dissolve: exact bit-packed random block visibility grid."""
import math
import numpy as np
from ..pool.gl import Pass, Built, prog, shaders

ID = "blockdissolve"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    b = max(1.0, float(p["block"]) * c.k)
    gh, gw = int(math.ceil(h / b)), int(math.ceil(w / b))
    if gh * gw > 4096:
        return None
    r = np.random.default_rng(int(p["seed"]) + 11).random((gh, gw))
    keep = (r >= pr).ravel()
    packed = np.packbits(keep.astype(np.uint8), bitorder="little")
    pad = (-len(packed)) % 4
    if pad:
        packed = np.concatenate([packed, np.zeros(pad, np.uint8)])
    words = np.frombuffer(packed.tobytes(), dtype="<u4").tolist()
    words += [0] * (128 - len(words))
    rw, rh = int(gw * b) + 1, int(gh * b) + 1
    return Built([Pass(SH["main"], {"u_gw": gw, "u_gh": gh, "u_rw": float(rw), "u_rh": float(rh), "u_bits": tuple(words)})], alpha=True)
