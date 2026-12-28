"""3D Card flip: perspective-projected textured quad with optional single-sided culling."""
import math
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "card"
SH = shaders(__file__)


def _rot(ax, ay, az):
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], np.float64)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], np.float64)
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], np.float64)
    return rx @ ry @ rz


def _homography_inv(src, dst):
    A = []
    b = []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        b.append(v)
    h = np.linalg.solve(np.array(A, np.float64), np.array(b, np.float64))
    H = np.array([[h[0], h[1], h[2]], [h[3], h[4], h[5]], [h[6], h[7], 1.0]], np.float64)
    return np.linalg.inv(H)


def build(p, c, w, h, opaque):
    Rm = _rot(math.radians(float(p["rx"])), math.radians(float(p["ry"]) + c.lt * float(p["spin"])), math.radians(float(p["rz"])))
    x0, y0, x1, y1 = getattr(c, "inner", None) or (0, 0, w, h)      # the media (the whole picture unless it spills)
    mh = float(y1 - y0)
    s = 0.5 * (x1 - x0) / mh
    V = np.array([[-s, -0.5, 0], [s, -0.5, 0], [s, 0.5, 0], [-s, 0.5, 0]], np.float64)
    p3 = V @ Rm.T
    zc = 3.2 - p3[:, 2] * (float(p["persp"]) / 100.0)
    sc = mh * (float(p["size"]) / 100.0) * 2.2
    dst = np.stack([w / 2.0 + p3[:, 0] / zc * sc, h / 2.0 + p3[:, 1] / zc * sc], 1)
    nrm = np.cross(p3[1] - p3[0], p3[2] - p3[1])
    if nrm[2] > 0 and not p["both"]:
        return Built([Pass(SH["clear"], {}, {}, "main")], alpha=True)
    src = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], np.float64)
    try:
        Hi = _homography_inv(src, dst)
    except np.linalg.LinAlgError:
        return Built([Pass(SH["clear"], {}, {}, "main")], alpha=True)
    n = -np.abs(nrm) / (np.linalg.norm(nrm) + 1e-6)
    sh = 1.0 - (float(p["light"]) * 0.5 / 100.0) * (1.0 - max(0.0, min(1.0, 0.35 + 0.65 * float(n @ np.array([-0.4, -0.5, 0.75])))))
    return Built([Pass(SH["main"], {"u_Hi": tuple(Hi.T.ravel().astype(np.float32).tolist()), "u_sh": float(sh)})], alpha=True)
