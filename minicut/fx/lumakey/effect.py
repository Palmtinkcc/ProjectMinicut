"""Color / luma key (fxpack): key out by brightness band or by RGB color distance."""
from ..pool.gl import Pass, Built, shaders, bgr

ID = "lumakey"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    is_col = 1 if p["key"] == "color" else 0
    soft = float(p["soft"]) / 100.0 * (0.4 if is_col else 0.3) + 1e-3
    return Built([Pass(SH["main"], {
        "u_mode": is_col,
        "u_col": bgr(p["color"]),
        "u_tol": float(p["tol"]) / 100.0 * 0.6,
        "u_low": float(p["low"]) / 100.0,
        "u_high": float(p["high"]) / 100.0,
        "u_soft": soft,
        "u_inv": 1 if p["invert"] else 0,
    })], alpha=True)
