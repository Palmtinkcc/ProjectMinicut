"""Edge line: draws Sobel contour lines over the picture."""
from ..pool.gl import Pass, Built, edges_passes, shaders, bgr

ID = "edgeline"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    op = float(p["opacity"]) / 100.0
    if op <= 0.0:
        return Built([])
    ps = edges_passes(w, h, float(p["width"]), c.k, out="edges")
    thr = float(p["threshold"]) / 100.0 * 0.4
    ps.append(Pass(SH["main"], {"u_thr": thr, "u_op": op, "u_col": bgr(p["color"])}, {"u_in": "in", "u_edges": "edges"}, "main"))
    return Built(ps)
