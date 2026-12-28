"""3D Sphere: wraps the layer around a turning 3D globe with directional shading."""
import math
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "sphere"
SH = shaders(__file__)


def _rot(ax, ay, az):
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], np.float32)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], np.float32)
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], np.float32)
    return rx @ ry @ rz


def build(p, c, w, h, opaque):
    x0, y0, x1, y1 = getattr(c, "inner", None) or (0, 0, w, h)      # the media (the whole picture unless it spills)
    Rm = _rot(math.radians(float(p["rx"])), math.radians(float(p["ry"]) + c.lt * float(p["spin"])), math.radians(float(p["rz"])))
    R = float(p["size"]) / 100.0 * 0.5
    return Built([Pass(SH["main"], {
        "u_R": R,
        "u_org": (x0, y0), "u_msz": (x1 - x0, y1 - y0),
        "u_light": float(p["light"]) / 100.0,
        "u_rm": tuple(Rm.T.ravel().tolist()),
    })], alpha=True)
