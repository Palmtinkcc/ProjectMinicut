"""Replace a chosen hue range with a destination color."""
from ..pool.gl import Pass, Built, shaders, bgr
from ...shared.deps import QColor

ID = "replace_color"
SH = shaders(__file__)


def _cv_hue_180(col):
    q = QColor(col)
    b, g, r = q.blue(), q.green(), q.red()
    mx, mn = max(r, g, b), min(r, g, b)
    d = mx - mn
    if d == 0: return 0.0
    if mx == r: h = 30.0 * (g - b) / d
    elif mx == g: h = 60.0 + 30.0 * (b - r) / d
    else: h = 120.0 + 30.0 * (r - g) / d
    return float(round(h) % 180)


def build(p, c, w, h, opaque):
    sh = _cv_hue_180(p.get("source_color", "#ff0000"))
    dst = bgr(p.get("dest_color", "#0000ff"))
    tol = float(p.get("tolerance", 30))
    soft_half = max(1.0, float(p.get("softness", 10)) / 2.0)
    return Built([Pass(SH["main"], {"u_sh": sh, "u_dst": dst, "u_tol": tol, "u_shalf": soft_half})])
