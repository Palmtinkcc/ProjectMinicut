"""Waveloq: picture drawn with wavy horizontal lines modulated by luminance."""
from ..pool.gl import Pass, Built, bgr, shaders

ID = "waveloq"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    sp = max(1.0, float(p["spacing"]) * float(c.k))
    n = max(2, int(h / sp))
    return Built([Pass(SH["main"], {
        "u_sp": sp,
        "u_n": n,
        "u_wave": float(p["wave"]) / 100.0,
        "u_freq": max(1.0, float(p["freq"]) * float(c.k)),
        "u_thick": max(1.0, float(p["thick"]) * float(c.k)) * 0.5,
        "u_aa": max(0.7, float(c.k)),
        "u_phase": float(c.lt) * float(p["speed"]),
        "u_inv": int(bool(p["invert"])),
        "u_col_lines": int(bool(p["color_lines"])),
        "u_ink": bgr(p["ink"]),
        "u_paper": bgr(p["paper"]),
    })], alpha=False)
