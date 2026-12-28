"""Retro look: faded colors, lifted blacks, warmth, softness blur, and red channel bleed."""
from ..pool.gl import Pass, Built, gauss_chain, shaders

ID = "retro"
SH = shaders(__file__)


def build(p, c, w, h, opaque):
    fade = float(p["fade"])
    lift = float(p["lift"])
    wm = float(p["warmth"]) / 100.0
    soft = float(p["soft"])
    bleed = float(p["bleed"])
    ssig = soft * c.k * 0.4
    ps = [Pass(SH["tone"], {
        "u_fade": fade,
        "u_lift": lift,
        "u_wm": wm,
        "u_mina": 0.7 if (soft > 0.0 and ssig < 0.35) else 0.0,
    }, {"u_in": "in"}, "r0")]
    cur = "r0"
    alpha_out = (soft > 0.0 and not opaque)
    if ssig >= 0.35:
        if not opaque:
            from ...render.glfx_lib import _PREM, _UNPREM
            ps.append(Pass(_PREM, {}, {"u_in": cur}, "rpm"))
            g_ps, g_tgt, _ = gauss_chain(w, h, ssig, ssig, src="rpm", prefix="rs", rgba=True)
            ps.extend(g_ps)
            ps.append(Pass(_UNPREM, {}, {"u_in": g_tgt}, "run"))
            g_tgt = "run"
        else:
            g_ps, g_tgt, _ = gauss_chain(w, h, ssig, ssig, src=cur, prefix="rs")
            ps.extend(g_ps)
        ps.append(Pass(SH["soft"], {}, {"u_in": cur, "u_bl": g_tgt}, "r2"))
        cur = "r2"
    if bleed > 0.0:
        bsig = max(0.5, bleed * c.k * 0.4)
        bsh = int(bleed * c.k * 0.5)
        g_ps, g_tgt, _ = gauss_chain(w, h, bsig, bsig, src=cur, prefix="rb", shrink=False)
        ps.extend(g_ps)
        ps.append(Pass(SH["bleed"], {"u_sh": bsh}, {"u_in": cur, "u_rb": g_tgt}, "main"))
        return Built(ps, alpha=alpha_out)
    ps[-1].out = "main"
    return Built(ps, alpha=alpha_out)
