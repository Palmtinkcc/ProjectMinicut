"""Text effects that change the letters (warps, per letter moves) or how they are painted (shadows, fills, lines).
Thai safe: a letter is moved together with its vowels and tone marks."""
import math, random, unicodedata
import cv2
import numpy as np
from ..shared.deps import *

SPECS = {}      # type -> (title, params, help)
SHAPE, LETTER, STYLE = {}, {}, {}


def A(k, label, d, lo=-180, hi=180): return (k, label + " °", "float", d, lo, hi)     # "°" = shown as a dial
def N(k, label, d, lo, hi): return (k, label, "float", d, lo, hi)
def C(k, label, d): return (k, label, "color", d, None, None)


def _add(table, typ, title, params, fn, help_):
    typ = "tx_" + typ; SPECS[typ] = (title, params, help_); table[typ] = fn


# ── whole text warps: (u, v) in -1..1 from the centre, H = text height, W = half width -> new x, y ─────────
def shape(typ, title, params, help_):
    def deco(fn): _add(SHAPE, typ, title, params, fn, help_); return fn
    return deco


def _warp(typ, title, help_, params, f): _add(SHAPE, typ, title, params, f, help_)


AMT = lambda d=50, lo=-100: N("amount", "Amount (%)", d, lo, 100)
k = lambda p: p["amount"] / 100.0
_warp("arch", "Arch", "Middle goes up or down.", [AMT()], lambda x, y, u, v, W, H, p: (x, y - k(p) * H * (1 - u * u)))
_warp("wave", "Wave", "Smooth waves; turn Phase to animate.", [AMT(40), N("waves", "Waves", 1.5, .5, 8), A("phase", "Phase", 0, -1440, 1440)],
      lambda x, y, u, v, W, H, p: (x, y + k(p) * H * .5 * math.sin(u * math.pi * p["waves"] + math.radians(p["phase"]))))
_warp("flag", "Flag", "Waves that grow to the right.", [AMT(50), A("phase", "Phase", 0, -1440, 1440)],
      lambda x, y, u, v, W, H, p: (x, y + k(p) * H * .5 * (u + 1) / 2 * math.sin(u * 4 + math.radians(p["phase"]))))
_warp("bulge", "Bulge", "Taller in the middle.", [AMT()], lambda x, y, u, v, W, H, p: (x, y * (1 + k(p) * (1 - u * u))))
_warp("pinch", "Pinch", "Thin waist in the middle.", [AMT(50, 0)], lambda x, y, u, v, W, H, p: (x, y * (1 - .8 * k(p) * (1 - u * u))))
_warp("rise", "Rise", "Climbs from left to right.", [AMT()], lambda x, y, u, v, W, H, p: (x, y - k(p) * H * u))
_warp("valley", "V shape", "Bends in a sharp V.", [AMT()], lambda x, y, u, v, W, H, p: (x, y - k(p) * H * abs(u)))
_warp("persp_top", "Perspective (top)", "Top narrower or wider.", [AMT()], lambda x, y, u, v, W, H, p: (x * (1 + .5 * k(p) * v), y))
_warp("persp_side", "Perspective (side)", "One side smaller.", [AMT()], lambda x, y, u, v, W, H, p: (x, y * (1 + .6 * k(p) * u)))
_warp("twist", "Twist", "Turns more towards the ends.", [A("angle", "Angle", 25, -90, 90)],
      lambda x, y, u, v, W, H, p: (x, y * math.cos(math.radians(p["angle"]) * u) + u * H * math.sin(math.radians(p["angle"]))))
_warp("fisheye", "Fisheye", "Swells like a lens.", [AMT()], lambda x, y, u, v, W, H, p: (x * (1 + .25 * k(p) * (1 - u * u)), y * (1 + k(p) * max(0, 1 - u * u * 1.5))))
_warp("zigzag", "Zigzag", "Sharp up and down line.", [AMT(40), N("waves", "Peaks", 3, 1, 10)],
      lambda x, y, u, v, W, H, p: (x, y + k(p) * H * .5 * (2 / math.pi) * math.asin(math.sin(u * math.pi * p["waves"]))))
_warp("stretch", "Stretch", "Wider or taller.", [N("x", "Width (%)", 130, 20, 300), N("y", "Height (%)", 100, 20, 300)],
      lambda x, y, u, v, W, H, p: (x * p["x"] / 100, y * p["y"] / 100))
_warp("rotate", "Rotate", "Turns the whole text.", [A("angle", "Angle", 20)],
      lambda x, y, u, v, W, H, p: (x * math.cos(math.radians(p["angle"])) - y * math.sin(math.radians(p["angle"])),
                                   x * math.sin(math.radians(p["angle"])) + y * math.cos(math.radians(p["angle"]))))
_warp("vskew", "Vertical slant", "Leans up or down.", [A("angle", "Angle", 12, -45, 45)], lambda x, y, u, v, W, H, p: (x, y - x * math.tan(math.radians(p["angle"]))))
_warp("mirror", "Mirror", "Flips the text.", [("h", "Left-right", "bool", True, None, None), ("v", "Up-down", "bool", False, None, None)],
      lambda x, y, u, v, W, H, p: (-x if p["h"] else x, -y if p["v"] else y))
_warp("melt", "Melt", "The bottom drips down.", [AMT(50, 0)],
      lambda x, y, u, v, W, H, p: (x, y + k(p) * H * max(0, v) ** 2 * abs(math.sin(x / H * 9) + .5 * math.sin(x / H * 23))))
_warp("rough", "Rough edges", "Hand cut look.", [AMT(30, 0), N("seed", "Seed", 1, 0, 100)],
      lambda x, y, u, v, W, H, p: (x + k(p) * H * .05 * math.sin(y * 1.7 + p["seed"] * 3 + x), y + k(p) * H * .05 * math.sin(x * 1.3 + p["seed"] * 7 + y)))


# ── per letter: f(i, n, p, H, random) -> dict(dx, dy, rot, sx, sy, shear, hide) ─────────
def _let(typ, title, help_, params, f): _add(LETTER, typ, title, params, f, help_)


seed = N("seed", "Seed", 1, 0, 100)
pos = lambda i, n: (i / (n - 1) * 2 - 1) if n > 1 else 0.0
_let("l_rotate", "Spin letters", "Turns every letter.", [A("angle", "Angle", 20)], lambda i, n, p, H, r: {"rot": p["angle"]})
_let("l_alt", "Alternate tilt", "Left, right, left...", [A("angle", "Angle", 15, -90, 90)], lambda i, n, p, H, r: {"rot": p["angle"] * (-1) ** i})
_let("l_random", "Random tilt", "Each letter its own tilt.", [A("angle", "Angle", 25, 0, 180), seed], lambda i, n, p, H, r: {"rot": r.uniform(-1, 1) * p["angle"]})
_let("l_hop", "Up and down", "Letters take turns.", [AMT(25)], lambda i, n, p, H, r: {"dy": k(p) * H * .5 * (-1) ** i})
_let("l_stairs", "Stairs", "Step by step.", [AMT(40)], lambda i, n, p, H, r: {"dy": -k(p) * H * pos(i, n)})
_let("l_scatter", "Scatter", "Spreads the letters.", [AMT(30, 0), seed], lambda i, n, p, H, r: {"dx": r.uniform(-1, 1) * k(p) * H, "dy": r.uniform(-1, 1) * k(p) * H})
_let("l_sizes", "Random sizes", "Ransom note.", [AMT(30, 0), seed], lambda i, n, p, H, r: {"sx": 1 + r.uniform(-1, 1) * k(p) * .7, "sy": 1 + r.uniform(-1, 1) * k(p) * .7})
_let("l_taper", "Big to small", "Size changes along the line.", [AMT()], lambda i, n, p, H, r: {"sx": 1 - .6 * k(p) * pos(i, n), "sy": 1 - .6 * k(p) * pos(i, n)})
_let("l_middle", "Big middle", "Middle letters stand out.", [AMT()], lambda i, n, p, H, r: {"sy": 1 + k(p) * (1 - pos(i, n) ** 2)})
_let("l_first", "Big first letter", "Drop cap style.", [N("amount", "Size (%)", 160, 50, 300)], lambda i, n, p, H, r: {"sx": k(p), "sy": k(p), "dy": -(k(p) - 1) * H * .2} if i == 0 else {})
_let("l_wave", "Letter wave", "Turn Phase to animate.", [AMT(40), A("phase", "Phase", 0, -1440, 1440)], lambda i, n, p, H, r: {"dy": k(p) * H * .5 * math.sin(i * .9 + math.radians(p["phase"]))})
_let("l_fan", "Fan", "Letters open like a fan.", [A("angle", "Angle", 35, -120, 120)], lambda i, n, p, H, r: {"rot": p["angle"] * pos(i, n), "dy": abs(pos(i, n)) ** 2 * H * p["angle"] / 180})
_let("l_squeeze", "Narrow letters", "Each letter thinner or fatter.", [N("amount", "Width (%)", 65, 20, 180)], lambda i, n, p, H, r: {"sx": k(p)})
_let("l_lean", "Lean letters", "Slants each letter in place.", [A("angle", "Angle", 20, -45, 45)], lambda i, n, p, H, r: {"shear": -math.tan(math.radians(p["angle"]))})
_let("l_domino", "Domino", "Falls more and more.", [A("angle", "Angle", 60, -90, 90)], lambda i, n, p, H, r: {"rot": p["angle"] * i / max(1, n - 1)})
_let("l_type", "Typewriter", "Keyframe Progress from 0 to 100.", [N("progress", "Progress (%)", 60, 0, 100)], lambda i, n, p, H, r: {"hide": i >= round(n * p["progress"] / 100)})
_let("l_fly", "Fly in", "Keyframe Progress; Direction is where they come from.", [N("progress", "Progress (%)", 60, 0, 100), A("angle", "Direction", 180)],
     lambda i, n, p, H, r: (lambda t: {"dx": math.sin(math.radians(p["angle"])) * H * 4 * (1 - t) ** 2, "dy": -math.cos(math.radians(p["angle"])) * H * 4 * (1 - t) ** 2,
                                       "hide": t <= 0})(min(1.0, max(0.0, p["progress"] / 100 * (n + 2) / 3 - i / 3))))
_let("l_pop", "Pop in", "Keyframe Progress from 0 to 100.", [N("progress", "Progress (%)", 60, 0, 100)],
     lambda i, n, p, H, r: (lambda t: {"sx": t, "sy": t, "hide": t <= 0})(min(1.0, max(0.0, p["progress"] / 100 * (n + 2) / 3 - i / 3))))


# ── paint styles (drawn by paint() below) ─────────
def _sty(typ, title, help_, params): _add(STYLE, typ, title, params, True, help_)


dist = lambda d=8, hi=100: N("dist", "Distance", d, 0, hi)
op = N("opacity", "Opacity (%)", 70, 0, 100)
_sty("shadow", "Drop shadow", "Soft shadow in any direction.", [dist(), A("angle", "Angle", 135), N("blur", "Blur", 4, 0, 50), C("color", "Color", "#000000"), op])
_sty("long", "Long shadow", "Flat long shadow.", [dist(30, 200), A("angle", "Angle", 135), C("color", "Color", "#333333"), op])
_sty("extrude", "3D block", "Gives the letters depth.", [dist(10, 60), A("angle", "Angle", 135), C("color", "Color", "#c2410c")])
_sty("glow", "Glow", "Soft light around.", [N("blur", "Size", 10, 1, 60), C("color", "Color", "#22d3ee")])
_sty("neon", "Neon", "White tube with coloured light.", [N("blur", "Size", 10, 1, 60), C("color", "Color", "#ff2bd6")])
_sty("outline2", "Second outline", "Another outline outside.", [N("width", "Width", 8, 1, 40), C("color", "Color", "#ffcc00")])
_sty("offline", "Offset line", "Outline shifted to one side.", [dist(6), A("angle", "Angle", 135), N("width", "Width", 2, 1, 15), C("color", "Color", "#22d3ee")])
_sty("hollow", "Hollow", "Outline only.", [N("width", "Width", 3, 1, 20), C("color", "Color", "#ffffff")])
_sty("gradient", "Gradient", "Two colours at any angle.", [C("color", "From", "#22d3ee"), C("color2", "To", "#d946ef"), A("angle", "Angle", 180)])
_sty("rainbow", "Rainbow", "All colours; Shift moves them.", [A("angle", "Angle", 90), A("phase", "Shift", 0, -1440, 1440)])
_sty("stripes", "Stripes", "Lines inside the letters.", [N("width", "Width", 6, 2, 40), A("angle", "Angle", 45), C("color", "Color", "#ef4444")])
_sty("dots", "Dots", "Dot pattern inside.", [N("width", "Size", 8, 4, 40), C("color", "Color", "#f59e0b")])
_sty("echo", "Echo", "Fading copies.", [N("count", "Copies", 3, 1, 10), dist(10), A("angle", "Angle", 135), C("color", "Color", "#60a5fa")])
_sty("rgb", "RGB split", "Red and blue edges.", [dist(5, 40), A("angle", "Angle", 90)])
_sty("box", "Background box", "Box behind the text.", [N("pad", "Padding", 14, 0, 80), N("round", "Roundness", 12, 0, 80), C("color", "Color", "#111827"), op])
_sty("underline", "Underline", "Line under each row.", [N("width", "Thickness", 5, 1, 30), N("dist", "Distance", 4, -20, 40), C("color", "Color", "#facc15")])
_sty("strike", "Strikethrough", "Line across each row.", [N("width", "Thickness", 4, 1, 30), C("color", "Color", "#ef4444")])
_sty("reflect", "Reflection", "Mirror image below.", [op, N("gap", "Gap", 0, 0, 40)])


# ── engine ─────────
def clusters(line):
    out = []
    for ch in line:
        if out and (unicodedata.category(ch)[0] == "M" or ch in "\u0e33\u0eb3\u200d" or out[-1].endswith("\u200d")): out[-1] += ch
        else: out.append(ch)
    return out


def letters_path(lines, font, fm, width, fx):
    """The outline of all rows, centred on a box `width` wide with its top left at (0, 0)."""
    path = QPainterPath(); path.setFillRule(Qt.WindingFill); moves = [(t, p) for t, p in fx if t in LETTER]
    n = sum(1 for l in lines for c in clusters(l) if c.strip()); i = 0; H = fm.height()
    for row, l in enumerate(lines):
        x0 = (width - fm.horizontalAdvance(l)) / 2; y = fm.ascent() + row * H
        if not moves: path.addText(x0, y, font, l); continue
        done = ""
        for cl in clusters(l):
            x = x0 + fm.horizontalAdvance(done); done += cl
            if not cl.strip(): continue
            g = QPainterPath(); g.setFillRule(Qt.WindingFill); g.addText(x, y, font, cl)
            cx, cy = x + fm.horizontalAdvance(cl) / 2, y - fm.ascent() * .35; hide = False
            for typ, p in moves:
                m = LETTER[typ](i, n, p, H, random.Random("%s/%d" % (p.get("seed", 0), i)))
                if m.get("hide"): hide = True; break
                t = QTransform(); t.translate(cx + m.get("dx", 0), cy + m.get("dy", 0)); t.rotate(m.get("rot", 0))
                t.shear(m.get("shear", 0), 0); t.scale(m.get("sx", 1), m.get("sy", 1)); t.translate(-cx, -cy); g = t.map(g)
                cx += m.get("dx", 0); cy += m.get("dy", 0)
            if not hide: path.addPath(g)
            i += 1
    return path


def warp(path, fx):
    for typ, p in fx:
        f = SHAPE.get(typ)
        if f is None or path.isEmpty(): continue
        box = path.boundingRect(); cx, cy = box.center().x(), box.center().y()
        W, H = max(1.0, box.width() / 2), max(1.0, box.height()); out = QPainterPath(); out.setFillRule(Qt.WindingFill)
        for poly in path.toSubpathPolygons():
            seq = list(poly); pts = []
            for a, b in zip(seq, seq[1:]):
                n = max(1, int(math.hypot(b.x() - a.x(), b.y() - a.y()) / 3))
                for j in range(n):
                    x = a.x() + (b.x() - a.x()) * j / n - cx; y = a.y() + (b.y() - a.y()) * j / n - cy
                    nx, ny = f(x, y, x / W, y / (H / 2), W, H, p); pts.append(QPointF(cx + nx, cy + ny))
            if pts: out.addPolygon(QPolygonF(pts)); out.closeSubpath()
        path = out
    return path


def _off(p, q, d=None):
    a = math.radians(p.get("angle", 0)); d = p.get("dist", 0) * q if d is None else d
    return d * math.sin(a), -d * math.cos(a)


def margin(fx, q):
    """Extra room the styles need around the letters (the same on every side, so the text stays centred)."""
    m = 0.0
    for t, p in fx:
        if t not in STYLE: continue
        v = p.get("dist", 0) * p.get("count", 1) + p.get("blur", 0) * 3 + p.get("pad", 0) + p.get("gap", 0)
        if t in ("tx_outline2", "tx_hollow", "tx_underline", "tx_strike"): v += p.get("width", 0) * 2
        if t == "tx_offline": v += p.get("width", 0)
        m = max(m, v * q)
    return int(math.ceil(min(m, 800)))


def _color(value, opacity=100):
    c = QColor(value); c.setAlphaF(c.alphaF() * max(0.0, min(1.0, opacity / 100.0))); return c


def _blurred(path, w, h, color, sigma, grow):
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied); img.fill(0)
    p = QPainter(img); p.setRenderHint(QPainter.Antialiasing)
    if grow > 0: p.strokePath(path, QPen(color, grow * 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    p.fillPath(path, color); p.end()
    if sigma < .5: return img
    a = np.frombuffer(img.constBits(), np.uint8, count=img.sizeInBytes()).reshape(h, img.bytesPerLine() // 4, 4)
    b = np.ascontiguousarray(cv2.GaussianBlur(a, (0, 0), sigma))
    return QImage(b.data, b.shape[1], h, b.strides[0], QImage.Format_ARGB32_Premultiplied).copy()


def paint(path, w, h, q, c, sw, fx, rows):
    """rows: (left, right, baseline, ascent) of each text row. Returns the finished picture."""
    on = {}
    for t, p in fx:
        if t in STYLE: on[t[3:]] = p
    img = QImage(w, h, QImage.Format_ARGB32_Premultiplied); img.fill(0)
    g = QPainter(img); g.setRenderHint(QPainter.Antialiasing)
    pen = lambda color, width: QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    box = path.boundingRect()

    def copy_at(dx, dy, color):
        s = path.translated(dx, dy)
        if sw > 0: g.strokePath(s, pen(color, sw * 2))
        g.fillPath(s, color)

    s = on.get("box")
    if s and not path.isEmpty():
        b = QPainterPath(); m = s["pad"] * q; b.addRoundedRect(box.adjusted(-m, -m, m, m), s["round"] * q, s["round"] * q); g.fillPath(b, _color(s["color"], s["opacity"]))
    s = on.get("long")
    if s:
        d = s["dist"] * q; steps = max(1, min(160, int(d)))
        layer = QImage(w, h, QImage.Format_ARGB32_Premultiplied); layer.fill(0); lp = QPainter(layer); lp.setRenderHint(QPainter.Antialiasing)
        for i in range(steps, 0, -1): lp.fillPath(path.translated(*_off(s, q, d * i / steps)), QColor(s["color"]))
        lp.end(); g.setOpacity(s["opacity"] / 100); g.drawImage(0, 0, layer); g.setOpacity(1)
    s = on.get("shadow")
    if s: g.drawImage(QPointF(*_off(s, q)), _blurred(path, w, h, _color(s["color"], s["opacity"]), s["blur"] * q, sw))
    for name in ("glow", "neon"):
        s = on.get(name)
        if s:
            layer = _blurred(path, w, h, QColor(s["color"]), s["blur"] * q * .7, sw + int(s["blur"] * q * .3))
            g.drawImage(0, 0, layer); g.drawImage(0, 0, layer)
    s = on.get("echo")
    if s:
        n = int(round(s["count"]))
        for i in range(n, 0, -1): copy_at(*_off(s, q, s["dist"] * q * i), _color(s["color"], 100 * (1 - i / (n + 1))))
    s = on.get("extrude")
    if s:
        d = max(1, int(s["dist"] * q))
        for i in range(d, 0, -1): copy_at(*_off(s, q, i), QColor(s["color"]))
    s = on.get("rgb")
    if s:
        dx, dy = _off(s, q); copy_at(dx, dy, QColor("#ff2040")); copy_at(-dx, -dy, QColor("#20d0ff"))
    s = on.get("outline2")
    if s: g.strokePath(path, pen(QColor(s["color"]), (sw + s["width"] * q) * 2))
    s = on.get("hollow")
    if s:
        o = QPainterPathStroker(); o.setWidth(s["width"] * q); o.setJoinStyle(Qt.RoundJoin)
        g.fillPath(o.createStroke(path.simplified()), QColor(s["color"]))
    else:
        if sw > 0: g.strokePath(path, pen(QColor(c["scolor"]), sw * 2))
        brush = QBrush(QColor("#ffffff" if "neon" in on else c["tcolor"]))
        s = on.get("rainbow") or on.get("gradient")
        if s:
            a = math.radians(s["angle"]); ctr = box.center(); r = (abs(math.sin(a)) * box.width() + abs(math.cos(a)) * box.height()) / 2
            d = QPointF(math.sin(a) * r, -math.cos(a) * r); gr = QLinearGradient(ctr - d, ctr + d)
            if "rainbow" in on:
                for i in range(13): gr.setColorAt(i / 12, QColor.fromHsvF((i / 12 + s["phase"] / 360) % 1.0, .9, 1.0))
            else: gr.setColorAt(0, QColor(s["color"])); gr.setColorAt(1, QColor(s["color2"]))
            brush = QBrush(gr)
        g.fillPath(path, brush)
    g.save(); g.setClipPath(path)
    s = on.get("stripes")
    if s:
        step = s["width"] * q * 2; R = math.hypot(w, h) / 2
        g.translate(w / 2, h / 2); g.rotate(s["angle"])
        for i in range(int(2 * R / step) + 1): g.fillRect(QRectF(-R + i * step, -R, step / 2, 2 * R), QColor(s["color"]))
    s = on.get("dots")
    if s:
        step = max(3.0, s["width"] * q); g.setPen(Qt.NoPen); g.setBrush(QColor(s["color"]))
        for iy in range(int(h / step) + 1):
            for ix in range(int(w / step) + 1): g.drawEllipse(QPointF(ix * step + (iy % 2) * step / 2, iy * step), step * .3, step * .3)
    g.restore()
    for name in ("underline", "strike"):
        s = on.get(name)
        if s:
            for left, right, base, asc in rows:
                y = base + (s["dist"] * q if name == "underline" else -asc * .32)
                g.fillRect(QRectF(left, y, right - left, s["width"] * q), QColor(s["color"]))
    g.end()
    s = on.get("reflect")
    if s and not path.isEmpty():
        flipped = img.mirrored(False, True); bottom = box.bottom() + s["gap"] * q
        out = img.copy(); g = QPainter(out); g.setOpacity(s["opacity"] / 200); g.setCompositionMode(QPainter.CompositionMode_DestinationOver)
        g.drawImage(QPointF(0, 2 * bottom - h), flipped); g.end(); img = out
    return img
