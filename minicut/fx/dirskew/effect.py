import math
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "dirskew"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    a = math.radians(float(p["angle"]))
    return Built([Pass(SH["main"], {"u_u": (math.cos(a), math.sin(a)), "u_k": math.tan(math.radians(float(p["amount"])))})], alpha=True)
