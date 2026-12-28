"""Frame detail panel drawn over the preview (Settings > Show Frame detail)."""
from ..shared.deps import *
from ..render import devstats as DS, gpupolicy as POL, glfx as GX
from ..render.effects import FX

CPU_C, GPU_C, DIM = "#ffb454", "#4ade80", "#97a1b8"


def paint_hud(view, p, top):
    from ..project.whatsnew import _register_fonts, _font, HEAD, BODY
    if not getattr(view, "_hud_fonts", False): _register_fonts(); view._hud_fonts = True
    app = view.app; st = DS.snapshot(); playing = bool(getattr(app, "playing", False))
    try: target = float(min(app.proj.fps, app.settings["preview_fps"]))
    except Exception: target = 30.0
    target = max(1.0, target); budget = 1000.0 / target

    effects = []                                       # (name, device, ms or None) of what is on screen now
    for c in app.proj.clips:
        if not (c["start"] <= app.t < c["start"] + c["dur"]): continue
        for e in c.get("effects") or ():
            if not e.get("on", True) or e.get("type") not in FX: continue
            dev = DS.device_of(e) or ("GPU" if POL.wanted() and GX.supported(e["type"]) else "CPU")
            d = DS.detail_of(e)
            effects.append((FX[e["type"]]["title"], dev, d["ms"] if d else None))
    effects.sort(key=lambda x: -(x[2] or 0))
    slow = next(((n, ms) for n, _, ms in effects if ms), None)
    frames = DS.recent()
    state, reasons = DS.diagnose(frames, budget, view._fps, target, playing, slow)

    w = min(360.0, view.width() - 16.0)
    if w < 220: return
    base = 156 + 17 * len(reasons)
    rows = max(0, min(len(effects), 8, int((view.height() - top - base - 34) // 18)))
    h = base + (24 + 18 * rows if rows else 0)

    def text(x, y, tw, s, px=12, color="#eef2ff", bold=False, family=BODY, align=Qt.AlignLeft):
        p.setFont(_font(family, px, QFont.Bold if bold else QFont.Normal)); p.setPen(QColor(color))
        p.drawText(QRectF(x, y, tw, px + 7), align | Qt.AlignVCenter, p.fontMetrics().elidedText(s, Qt.ElideRight, int(tw)))

    p.save(); p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(255, 255, 255, 30), 1)); p.setBrush(QColor(9, 11, 18, 222))
    p.drawRoundedRect(QRectF(8, top, w, h), 12, 12)
    x, y, iw = 20.0, top + 10.0, w - 24.0

    color, word = {"idle": (DIM, "หยุดอยู่"), "smooth": (GPU_C, "ลื่นไหล"), "stutter": ("#ff5d6c", "กระตุก")}[state]
    text(x, y, iw - 90, ("%.0f FPS" % view._fps) if playing else "— FPS", 22, "#ffffff", True, HEAD)
    chip = QRectF(x + iw - 82, y + 3, 82, 22); c = QColor(color); c.setAlpha(40)
    p.setPen(Qt.NoPen); p.setBrush(c); p.drawRoundedRect(chip, 11, 11)
    text(chip.left(), y + 5, chip.width(), word, 12, color, True, align=Qt.AlignHCenter)
    y += 32
    size = "%dx%d" % (st["w"], st["h"]) if st["w"] and st["h"] else "—"
    text(x, y, iw, "%s  |  %s  |  %.1f / %.1f ms ต่อเฟรม" % (st["engine"], size, st["frame_ms"], budget), 11, DIM)
    y += 22

    cpu, gpu = st["cpu"], st["gpu"]                    # share of this frame's render time
    text(x, y, iw / 2, "CPU %.0f%%" % cpu, 13, CPU_C, True, HEAD)
    text(x + iw / 2, y, iw / 2, "GPU %.0f%%" % gpu, 13, GPU_C, True, HEAD, Qt.AlignRight)
    y += 23
    p.setPen(Qt.NoPen); p.setBrush(QColor(CPU_C)); p.drawRoundedRect(QRectF(x, y, iw, 7), 3.5, 3.5)
    gw = iw * max(0.0, min(100.0, gpu)) / 100.0
    if gw > 0: p.setBrush(QColor(GPU_C)); p.drawRoundedRect(QRectF(x + iw - gw, y, gw, 7), 3.5, 3.5)
    y += 16

    graph = QRectF(x, y, iw, 36)                       # recent frame times; the line is the budget
    scale = max([budget * 2] + [ms for ms, _ in frames])
    bw = graph.width() / 60.0
    p.setPen(Qt.NoPen)
    for i, (ms, _) in enumerate(frames[-60:]):
        bh = max(1.0, graph.height() * ms / scale)
        p.setBrush(QColor("#ff5d6c" if ms > budget else "#5b6b95"))
        p.drawRect(QRectF(graph.left() + i * bw, graph.bottom() - bh, max(1.0, bw - 1), bh))
    ly = graph.bottom() - graph.height() * budget / scale
    p.setPen(QPen(QColor(255, 255, 255, 110), 1, Qt.DashLine)); p.drawLine(QPointF(graph.left(), ly), QPointF(graph.right(), ly))
    y += 44
    for line in reasons:
        text(x, y, iw, line, 12, color if state == "stutter" else DIM); y += 17
    if rows:
        y += 8
        text(x, y, iw, "เอฟเฟกต์บนจอ (%d)" % len(effects), 12, "#ffffff", True); y += 20
        for name, dev, ms in effects[:rows]:
            text(x, y, iw - 110, name, 11)
            text(x + iw - 108, y, 36, dev, 11, GPU_C if dev == "GPU" else CPU_C, True)
            text(x + iw - 70, y, 70, "%.2f ms" % ms if ms is not None else "—", 11, DIM, align=Qt.AlignRight)
            y += 18
    p.restore()
