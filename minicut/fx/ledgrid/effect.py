"""LED screen pixel matrix (round or square LEDs with optional bloom glow)."""
from ..pool.gl import Pass, Built, down_pass, gauss_chain, shaders, bgr

ID = "ledgrid"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    s = max(1.0, float(p["size"]) * c.k)
    gw, gh = max(1, int(w / s)), max(1, int(h / s))
    u_led = {
        "u_s": s,
        "u_r": float(p["fill"]) / 100.0 * 0.5,
        "u_sq": 1 if p["shape"] == "square" else 0,
        "u_br": 1.0 + float(p["bright"]) / 100.0,
        "u_aa": s / max(1.0, c.k),
    }
    ps = [down_pass("in", w, h, gw, gh, "ld")]
    gl_amt = float(p["glow"]) / 100.0
    gap = bgr(p["gap"])
    if gl_amt <= 0.0:
        ps.append(Pass(SH["direct"], {**u_led, "u_gap": gap}, {"u_in": "in", "u_sm": "ld"}, "main"))
        return Built(ps)
    ps.append(Pass(SH["cells"], u_led, {"u_sm": "ld"}, "l0", dt="f2"))
    g_ps, g_tgt, _ = gauss_chain(w, h, max(0.4, s * 0.6), max(0.4, s * 0.6), src="l0", prefix="lg")
    for q in g_ps:
        q.dt = "f2"
    ps.extend(g_ps)
    ps.append(Pass(SH["fin"], {"u_gl": gl_amt, "u_gap": gap}, {"u_in": "in", "u_l0": "l0", "u_glow": g_tgt}, "main"))
    return Built(ps)
