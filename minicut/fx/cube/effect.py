"""3D Cube: up to 3 visible front faces projected with homographies and flat shading."""
import math
import numpy as np
from ..pool.gl import Pass, Built, shaders

ID = "cube"
SH = shaders(__file__)
_FACES = ((0, 1, 2, 3), (5, 4, 7, 6), (4, 0, 3, 7), (1, 5, 6, 2), (4, 5, 1, 0), (3, 2, 6, 7))
_V = np.array([[-0.5, -0.5, -0.5], [0.5, -0.5, -0.5], [0.5, 0.5, -0.5], [-0.5, 0.5, -0.5],
               [-0.5, -0.5, 0.5], [0.5, -0.5, 0.5], [0.5, 0.5, 0.5], [-0.5, 0.5, 0.5]], np.float64)


def _rot(ax, ay, az):
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]], np.float64)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]], np.float64)
    rz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]], np.float64)
    return rx @ ry @ rz


def _homography_inv(src, dst):
    A, b = [], []
    for (x, y), (u, v) in zip(src, dst):
        A.append([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.append(u)
        A.append([0, 0, 0, x, y, 1, -v * x, -v * y]); b.append(v)
    h = np.linalg.solve(np.array(A, np.float64), np.array(b, np.float64))
    return np.linalg.inv(np.array([[h[0], h[1], h[2]], [h[3], h[4], h[5]], [h[6], h[7], 1.0]], np.float64))


def build(p, c, w, h, opaque):
    Rm = _rot(math.radians(float(p["rx"])), math.radians(float(p["ry"]) + c.lt * float(p["spin"])), math.radians(float(p["rz"])))
    p3 = _V @ Rm.T
    zc = 3.2 - p3[:, 2] * (float(p["persp"]) / 100.0)
    x0, y0, x1, y1 = getattr(c, "inner", None) or (0, 0, w, h)      # the media (the whole picture unless it spills)
    sc = float(y1 - y0) * (float(p["size"]) / 100.0) * 2.2
    p2 = np.stack([w / 2.0 + p3[:, 0] / zc * sc, h / 2.0 + p3[:, 1] / zc * sc], 1)
    src = np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], np.float64)
    light = float(p["light"]) / 100.0
    mats, ks = [], []
    for fi in sorted(range(6), key=lambda i: float(np.mean(p3[list(_FACES[i]), 2]))):
        q = list(_FACES[fi])
        nrm = np.cross(p3[q[1]] - p3[q[0]], p3[q[2]] - p3[q[1]])
        if nrm[2] > 0:
            continue
        try:
            Hi = _homography_inv(src, p2[q])
        except np.linalg.LinAlgError:
            continue
        n = -nrm / (np.linalg.norm(nrm) + 1e-6)
        k = 1.0 - light * (1.0 - max(0.0, min(1.0, 0.35 + 0.65 * float(n @ np.array([-0.4, -0.5, 0.75])))))
        mats.append(tuple(Hi.T.ravel().astype(np.float32).tolist()))
        ks.append(float(k))
    nf = len(mats)
    ident = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)
    while len(mats) < 3:
        mats.append(ident)
        ks.append(0.0)
    return Built([Pass(SH["main"], {
        "u_nf": nf,
        "u_h0": mats[0], "u_h1": mats[1], "u_h2": mats[2],
        "u_k": tuple(ks[:3]),
    })], alpha=True)
