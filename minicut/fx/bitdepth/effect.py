"""4 / 8 / 16-bit retro color quantization with Bayer 4x4 dithering and pixel scaling."""
from ..pool.gl import Pass, Built, down_pass, shaders

ID = "bitdepth"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    s = max(1, int(max(1.0, float(p["pixel"]) * c.k)))
    sw, sh = max(1, w // s), max(1, h // s)
    bits = {"4": 4, "8": 8, "16": 16}.get(p["bits"], 8)
    dith = float(p["dither"]) / 100.0 * 0.5
    ps = [
        down_pass("in", w, h, sw, sh, "bd"),
        Pass(SH["main"], {"u_bits": bits, "u_dith": dith}, {"u_in": "bd"}, "main"),
    ]
    return Built(ps, alpha=not opaque)
