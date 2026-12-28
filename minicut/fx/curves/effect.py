"""RGB + master curves via exact 256-entry uint8 LUT packed into 192 uint32s."""
import struct
import numpy as np

from ..pool.gl import Pass, Built, shaders
from ...shared.core import DEFAULT_CURVE, IDENT, curve_eval

ID = "curves"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    curve = p.get("curve") or DEFAULT_CURVE
    if all(curve.get(k, IDENT) == IDENT for k in "mrgb"):
        return Built([])
    xs = np.linspace(0, 1, 256)
    lut = np.stack(
        [np.clip(curve_eval(curve["m"], curve_eval(curve[ch], xs)) * 255.0 + 0.5, 0, 255).astype(np.uint8)
         for ch in ("b", "g", "r")],
        axis=-1,
    )
    words = struct.unpack("<192I", np.ascontiguousarray(lut).tobytes())
    return Built([Pass(SH["main"], {"u_lut": words})])
