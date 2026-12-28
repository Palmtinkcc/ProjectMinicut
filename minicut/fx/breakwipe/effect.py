"""Break wipe: straight split (jagged == 0) on GPU; jagged noise crack stays on CPU."""
from ..pool.gl import Pass, Built, prog, xform, shaders

ID = "breakwipe"
SH = shaders(__file__)


def _inv(M):
    (a, b, tx), (c, d, ty) = M
    det = a * d - b * c
    if abs(det) < 1e-12:
        return None
    return (d / det, -b / det, (b * ty - d * tx) / det), (-c / det, a / det, (c * tx - a * ty) / det)


def build(p, c, w, h, opaque):
    if float(p["jagged"]) > 0.0:
        return None
    pr = prog(p, c)
    if pr <= 0.0:
        return Built([])
    d = pr * w * 0.6
    a = float(p["tilt"]) * pr
    il = _inv(xform(w, h, -d, pr * h * 0.2, -a, 1.0, 0.0, 1.0))
    ir = _inv(xform(w, h, d, pr * h * 0.3, a, 1.0, 1.0, 1.0))
    if il is None or ir is None:
        return None
    return Built([Pass(SH["main"], {
        "u_l0": il[0], "u_l1": il[1],
        "u_r0": ir[0], "u_r1": ir[1],
        "u_hw": w * 0.5,
    })], alpha=True)
