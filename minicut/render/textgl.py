"""GPU Text Rendering & Text Effects (Approach C) with automatic CPU fallback.

Rasters each unique grapheme cluster once into a cached 2-channel Glyph Atlas
(fill + stroke), then executes all per-letter transforms (LETTER), whole-text
warps (SHAPE + text_curve), and paint styles (STYLE) on the GPU via glfx passes.
"""
import math
import random
from collections import OrderedDict

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QFont, QFontMetrics, QImage, QPainter, QPainterPath, QPen

from . import textfx
from .glfx import Built, Pass
from .glfx_lib import _fs, gauss_chain

_ATLAS_CACHE = OrderedDict()
_ATLAS_MAX = 48

_INST_VERT = """#version 330
in vec2 a_pos;       // 0..1 unit quad
in vec4 a_dst;       // cx, cy, hw, hh (destination box around glyph center)
in vec4 a_uv;        // u0, v0, u1, v1 (normalized atlas UV)
in vec4 a_xf;        // cos_r*sx, -sin_r*sx, sin_r*sy, cos_r*sy (combined 2x2)
in vec2 a_sh;        // shear_x, pad
uniform vec2 u_size;
out vec2 v_auv;
void main() {
  vec2 loc = (a_pos - 0.5) * 2.0 * a_dst.zw;
  // Apply scale/shear/rotation around glyph center
  vec2 sh = vec2(loc.x + a_sh.x * loc.y, loc.y);
  vec2 dp = a_dst.xy + vec2(dot(a_xf.xy, sh), dot(a_xf.zw, sh));
  v_auv = mix(a_uv.xy, a_uv.zw, a_pos);
  gl_Position = vec4((dp + 0.5) / u_size * 2.0 - 1.0, 0.0, 1.0);
}
"""

_INST_FRAG = _fs("""
uniform sampler2D u_atlas;
in vec2 v_auv;
void main() {
  vec2 cov = texture(u_atlas, v_auv).rg; // r=fill, g=stroke
  float a = max(cov.r, cov.g);
  o = vec4(cov.r, cov.g, 0.0, a);
}
""")

_WARP_FRAG = _fs("""
uniform vec2 u_ctr, u_wh; // center (cx, cy), half-width W and height H
uniform int u_op;         // 0=curve, 1..18=SHAPE
uniform float u_p0, u_p1, u_p2;
uniform int u_b0, u_b1;

vec2 inv_warp(vec2 p) {
  vec2 d = p - u_ctr;
  float x = d.x, y = d.y;
  float W = max(1.0, u_wh.x), H = max(1.0, u_wh.y);
  float u = x / W;
  float v = y / (H * 0.5);
  if (u_op == 0) {
    // text_curve: inverse of arc bend
    float R = u_p0;
    if (abs(R) > 1e-3) {
      float dy = y + R;
      float r = length(vec2(x, dy));
      float ang = atan(x, R > 0.0 ? dy : -dy);
      float sx = ang * abs(R);
      float sy = (R > 0.0 ? (r - R) : (R + r));
      // wait: forward was ang = x/R, r = R - y -> dy = R - r
      sy = (R > 0.0 ? (R - r) : (R + r));
      return u_ctr + vec2(ang * R, sy);
    }
    return p;
  } else if (u_op == 1) { // arch
    return u_ctr + vec2(x, y + u_p0 * H * (1.0 - u * u));
  } else if (u_op == 2) { // wave
    return u_ctr + vec2(x, y - u_p0 * H * 0.5 * sin(u * 3.14159265 * u_p1 + u_p2));
  } else if (u_op == 3) { // flag
    return u_ctr + vec2(x, y - u_p0 * H * 0.5 * (u + 1.0) * 0.5 * sin(u * 4.0 + u_p1));
  } else if (u_op == 4) { // bulge
    float s = 1.0 + u_p0 * (1.0 - u * u);
    return u_ctr + vec2(x, y / max(0.05, s));
  } else if (u_op == 5) { // pinch
    float s = 1.0 - 0.8 * u_p0 * (1.0 - u * u);
    return u_ctr + vec2(x, y / max(0.05, s));
  } else if (u_op == 6) { // rise
    return u_ctr + vec2(x, y + u_p0 * H * u);
  } else if (u_op == 7) { // valley
    return u_ctr + vec2(x, y + u_p0 * H * abs(u));
  } else if (u_op == 8) { // persp_top
    float s = 1.0 + 0.5 * u_p0 * v;
    return u_ctr + vec2(x / max(0.05, s), y);
  } else if (u_op == 9) { // persp_side
    float s = 1.0 + 0.6 * u_p0 * u;
    return u_ctr + vec2(x, y / max(0.05, s));
  } else if (u_op == 10) { // twist
    float a = u_p0 * u;
    float cs = cos(a), sn = sin(u_p0);
    return u_ctr + vec2(x, (y - u * H * sn) / (abs(cs) < 0.05 ? sign(cs + 1e-4) * 0.05 : cs));
  } else if (u_op == 11) { // fisheye
    float sx = 1.0 + 0.25 * u_p0 * (1.0 - u * u);
    float sy = 1.0 + u_p0 * max(0.0, 1.0 - u * u * 1.5);
    return u_ctr + vec2(x / max(0.05, sx), y / max(0.05, sy));
  } else if (u_op == 12) { // zigzag
    return u_ctr + vec2(x, y - u_p0 * H * 0.5 * (2.0 / 3.14159265) * asin(sin(u * 3.14159265 * u_p1)));
  } else if (u_op == 13) { // stretch
    return u_ctr + vec2(x / max(0.05, u_p0), y / max(0.05, u_p1));
  } else if (u_op == 14) { // rotate
    float cs = cos(u_p0), sn = sin(u_p0);
    return u_ctr + vec2(x * cs + y * sn, -x * sn + y * cs);
  } else if (u_op == 15) { // vskew
    return u_ctr + vec2(x, y + x * u_p0);
  } else if (u_op == 16) { // mirror
    return u_ctr + vec2(u_b0 != 0 ? -x : x, u_b1 != 0 ? -y : y);
  } else if (u_op == 17) { // melt
    float drip = u_p0 * H * max(0.0, v) * max(0.0, v) * abs(sin(x / H * 9.0) + 0.5 * sin(x / H * 23.0));
    return u_ctr + vec2(x, y - drip);
  } else if (u_op == 18) { // rough
    float dx = u_p0 * H * 0.05 * sin(y * 1.7 + u_p1 * 3.0 + x);
    float dy = u_p0 * H * 0.05 * sin(x * 1.3 + u_p1 * 7.0 + y);
    return u_ctr + vec2(x - dx, y - dy);
  }
  return p;
}

void main() {
  vec2 sp = inv_warp(floor(gl_FragCoord.xy));
  vec2 uv = (sp + 0.5) / u_size;
  if (uv.x < 0.0 || uv.x > 1.0 || uv.y < 0.0 || uv.y > 1.0) {
    o = vec4(0.0);
    return;
  }
  o = texture(u_in, uv);
}
""")

_SHAPE_OPS = {
    "tx_arch": 1, "tx_wave": 2, "tx_flag": 3, "tx_bulge": 4, "tx_pinch": 5,
    "tx_rise": 6, "tx_valley": 7, "tx_persp_top": 8, "tx_persp_side": 9,
    "tx_twist": 10, "tx_fisheye": 11, "tx_zigzag": 12, "tx_stretch": 13,
    "tx_rotate": 14, "tx_vskew": 15, "tx_mirror": 16, "tx_melt": 17, "tx_rough": 18,
}

_BOX_FRAG = _fs("""
uniform vec4 u_rect; // x0, y0, x1, y1
uniform float u_rad;
uniform vec4 u_col;  // premul b, g, r, a
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 c = (u_rect.xy + u_rect.zw) * 0.5;
  vec2 hs = max(vec2(1.0), (u_rect.zw - u_rect.xy) * 0.5);
  float r = min(u_rad, min(hs.x, hs.y));
  vec2 q = abs(xy - c) - (hs - vec2(r));
  float d = length(max(q, 0.0)) + min(max(q.x, q.y), 0.0) - r;
  float m = clamp(0.5 - d, 0.0, 1.0);
  vec4 bg = texture(u_in, v_uv);
  vec4 bx = vec4(u_col.rgb * m, u_col.a * m);
  o = bg + bx * (1.0 - bg.a);
}
""")

_LONG_FRAG = _fs("""
uniform sampler2D u_mask;
uniform vec2 u_off;
uniform int u_steps;
uniform vec4 u_col; // premul b, g, r, a
void main() {
  float a = 0.0;
  for (int i = 1; i <= u_steps; i++) {
    vec2 sp = floor(gl_FragCoord.xy) - u_off * (float(i) / float(u_steps));
    vec2 uv = (sp + 0.5) / u_size;
    if (uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0) {
      vec2 cov = texture(u_mask, uv).rg;
      a = max(a, max(cov.r, cov.g));
    }
  }
  vec4 bg = texture(u_in, v_uv);
  vec4 sh = vec4(u_col.rgb * a, u_col.a * a);
  o = bg + sh * (1.0 - bg.a);
}
""")

_EXTRUDE_FRAG = _fs("""
uniform sampler2D u_mask;
uniform vec2 u_off;
uniform int u_steps;
uniform vec3 u_col;
void main() {
  float a = 0.0;
  for (int i = 1; i <= u_steps; i++) {
    vec2 sp = floor(gl_FragCoord.xy) - u_off * (float(i) / float(u_steps));
    vec2 uv = (sp + 0.5) / u_size;
    if (uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0) {
      vec2 cov = texture(u_mask, uv).rg;
      a = max(a, max(cov.r, cov.g));
    }
  }
  vec4 bg = texture(u_in, v_uv);
  vec4 ex = vec4(u_col * a, a);
  o = bg + ex * (1.0 - bg.a);
}
""")

_SHADOW_FRAG = _fs("""
uniform sampler2D u_sh;
uniform vec2 u_off;
uniform vec4 u_col; // premul b, g, r, a
void main() {
  vec2 sp = floor(gl_FragCoord.xy) - u_off;
  vec2 uv = (sp + 0.5) / u_size;
  float a = 0.0;
  if (uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0) {
    a = texture(u_sh, uv).a;
  }
  vec4 bg = texture(u_in, v_uv);
  vec4 sh = vec4(u_col.rgb * a, u_col.a * a);
  o = bg + sh * (1.0 - bg.a);
}
""")

_GLOW_FRAG = _fs("""
uniform sampler2D u_sh;
uniform vec3 u_col;
void main() {
  float a = clamp(texture(u_sh, v_uv).a * 1.6, 0.0, 1.0);
  vec4 bg = texture(u_in, v_uv);
  vec4 glw = vec4(u_col * a, a);
  o = bg + glw * (1.0 - bg.a);
}
""")

_ECHO_FRAG = _fs("""
uniform sampler2D u_mask;
uniform vec2 u_off;
uniform int u_count;
uniform vec3 u_col;
void main() {
  vec4 acc = texture(u_in, v_uv);
  for (int i = u_count; i >= 1; i--) {
    vec2 sp = floor(gl_FragCoord.xy) - u_off * float(i);
    vec2 uv = (sp + 0.5) / u_size;
    if (uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0) {
      vec2 cov = texture(u_mask, uv).rg;
      float m = max(cov.r, cov.g);
      float op = 1.0 - float(i) / float(u_count + 1);
      float a = m * op;
      vec4 ec = vec4(u_col * a, a);
      acc = ec + acc * (1.0 - ec.a);
    }
  }
  o = acc;
}
""")

_RGB_FRAG = _fs("""
uniform sampler2D u_mask;
uniform vec2 u_off;
void main() {
  vec4 bg = texture(u_in, v_uv);
  vec2 uv1 = (floor(gl_FragCoord.xy) - u_off + 0.5) / u_size;
  vec2 uv2 = (floor(gl_FragCoord.xy) + u_off + 0.5) / u_size;
  float a1 = (uv1.x >= 0.0 && uv1.x <= 1.0 && uv1.y >= 0.0 && uv1.y <= 1.0) ? max(texture(u_mask, uv1).r, texture(u_mask, uv1).g) : 0.0;
  float a2 = (uv2.x >= 0.0 && uv2.x <= 1.0 && uv2.y >= 0.0 && uv2.y <= 1.0) ? max(texture(u_mask, uv2).r, texture(u_mask, uv2).g) : 0.0;
  vec3 c1 = vec3(0.25098, 0.12549, 1.0); // #ff2040 in BGR
  vec3 c2 = vec3(1.0, 0.81569, 0.12549); // #20d0ff in BGR
  vec4 p1 = vec4(c1 * a1, a1);
  vec4 p2 = vec4(c2 * a2, a2);
  vec4 res = p1 + bg * (1.0 - p1.a);
  o = p2 + res * (1.0 - p2.a);
}
""")

_DILATE_FRAG = _fs("""
uniform int u_r;
uniform vec2 u_dir;
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float m = 0.0;
  for (int i = -u_r; i <= u_r; i++) {
    vec2 uv = (xy + u_dir * float(i) + 0.5) / u_size;
    if (uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0) {
      vec2 cov = texture(u_in, uv).rg;
      m = max(m, max(cov.r, cov.g));
    }
  }
  o = vec4(0.0, 0.0, 0.0, m);
}
""")

_OUTLINE2_FRAG = _fs("""
uniform sampler2D u_dl;
uniform vec3 u_col;
void main() {
  vec4 bg = texture(u_in, v_uv);
  float a = texture(u_dl, v_uv).a;
  vec4 ol = vec4(u_col * a, a);
  o = ol + bg * (1.0 - ol.a);
}
""")

_OFFLINE_FRAG = _fs("""
uniform sampler2D u_mask;
uniform vec2 u_off;
uniform float u_w;
uniform vec3 u_col;
void main() {
  vec4 bg = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy) - u_off;
  int r = max(1, int(ceil(u_w)));
  float mx = 0.0, mn = 1.0;
  for (int j = -r; j <= r; j++) {
    for (int i = -r; i <= r; i++) {
      if (float(i * i + j * j) > u_w * u_w + 0.5) continue;
      vec2 uv = (xy + vec2(float(i), float(j)) + 0.5) / u_size;
      float v = (uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0) ? texture(u_mask, uv).r : 0.0;
      mx = max(mx, v);
      mn = min(mn, v);
    }
  }
  float a = clamp(mx - mn, 0.0, 1.0);
  vec4 ol = vec4(u_col * a, a);
  o = ol + bg * (1.0 - ol.a);
}
""")

_FILL_FRAG = _fs("""
uniform sampler2D u_mask;
uniform vec3 u_tcol, u_scol, u_gcol1, u_gcol2, u_pat_col;
uniform vec2 u_ctr, u_gdir;
uniform float u_gr, u_rphase, u_st_step, u_st_ang, u_dt_step;
uniform int u_hollow, u_hw, u_grad_mode; // grad_mode: 0=solid, 1=gradient, 2=rainbow
uniform int u_has_stripes, u_has_dots;

void main() {
  vec4 bg = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 cov = texture(u_mask, v_uv).rg; // r=fill, g=stroke
  float f_cov = cov.r;
  float s_cov = cov.g;

  vec4 fg = vec4(0.0);
  if (u_hollow != 0) {
    // Hollow: edge of fill_cov
    int r = max(1, u_hw);
    float mx = 0.0, mn = 1.0;
    for (int j = -r; j <= r; j++) {
      for (int i = -r; i <= r; i++) {
        if (float(i * i + j * j) > float(r * r) + 0.5) continue;
        vec2 uv = (xy + vec2(float(i), float(j)) + 0.5) / u_size;
        float v = (uv.x >= 0.0 && uv.x <= 1.0 && uv.y >= 0.0 && uv.y <= 1.0) ? texture(u_mask, uv).r : 0.0;
        mx = max(mx, v);
        mn = min(mn, v);
      }
    }
    float ha = clamp(mx - mn, 0.0, 1.0);
    fg = vec4(u_gcol1 * ha, ha);
  } else {
    vec3 fill_rgb = u_tcol;
    if (u_grad_mode == 1) {
      float t = clamp(dot(xy - u_ctr, u_gdir) / max(1.0, u_gr * 2.0) + 0.5, 0.0, 1.0);
      fill_rgb = mix(u_gcol1, u_gcol2, t);
    } else if (u_grad_mode == 2) {
      float t = dot(xy - u_ctr, u_gdir) / max(1.0, u_gr * 2.0) + 0.5 + u_rphase;
      fill_rgb = hsv2bgr(vec3(fract(t), 0.9, 1.0));
    }
    // Composite stroke then fill (matching QPainter strokePath then fillPath)
    vec4 st = vec4(u_scol * s_cov, s_cov);
    vec4 fl = vec4(fill_rgb * f_cov, f_cov);
    fg = fl + st * (1.0 - fl.a);
  }

  if (u_has_stripes != 0 && f_cov > 0.0) {
    vec2 d = xy - u_size * 0.5;
    float cs = cos(u_st_ang), sn = sin(u_st_ang);
    float rx = d.x * cs + d.y * sn;
    float m = step(fract(rx / max(2.0, u_st_step)), 0.5);
    vec4 pat = vec4(u_pat_col * (m * f_cov), m * f_cov);
    fg = pat + fg * (1.0 - pat.a);
  }
  if (u_has_dots != 0 && f_cov > 0.0) {
    float step_d = max(3.0, u_dt_step);
    float iy = floor(xy.y / step_d + 0.5);
    float ox = mod(iy, 2.0) * step_d * 0.5;
    vec2 cell = vec2(floor((xy.x - ox) / step_d + 0.5) * step_d + ox, iy * step_d);
    float d = length(xy - cell);
    float m = clamp(step_d * 0.3 - d + 0.5, 0.0, 1.0);
    vec4 pat = vec4(u_pat_col * (m * f_cov), m * f_cov);
    fg = pat + fg * (1.0 - pat.a);
  }

  o = fg + bg * (1.0 - fg.a);
}
""")

_LINES_FRAG = _fs("""
uniform int u_n;
uniform vec4 u_bars[32]; // x0, y0, x1, y1
uniform vec3 u_cols[32];
void main() {
  vec4 acc = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  for (int i = 0; i < u_n; i++) {
    vec4 b = u_bars[i];
    if (xy.x >= b.x && xy.x <= b.z && xy.y >= b.y && xy.y <= b.w) {
      vec4 ln = vec4(u_cols[i], 1.0);
      acc = ln + acc * (1.0 - ln.a);
    }
  }
  o = acc;
}
""")

_REFLECT_FRAG = _fs("""
uniform float u_ref_y, u_op;
void main() {
  vec4 bg = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  float sy = 2.0 * u_ref_y - xy.y;
  vec2 suv = (vec2(xy.x, sy) + 0.5) / u_size;
  vec4 rf = vec4(0.0);
  if (suv.x >= 0.0 && suv.x <= 1.0 && suv.y >= 0.0 && suv.y <= 1.0) {
    rf = texture(u_in, suv) * u_op;
  }
  // DestinationOver: draw rf behind bg
  o = bg + rf * (1.0 - bg.a);
}
""")

_UNPREM_TEXT = _fs("""
void main() {
  vec4 c = texture(u_in, v_uv);
  o = vec4(c.a > 1e-4 ? clamp(c.rgb / c.a, 0.0, 1.0) : vec3(0.0), clamp(c.a, 0.0, 1.0));
}
""")


def _bgr(col):
    from ..shared.deps import QColor
    q = QColor(col)
    return (q.blueF(), q.greenF(), q.redF())


def _rgba_premul(col, op=100.0):
    from ..shared.deps import QColor
    q = QColor(col)
    a = q.alphaF() * max(0.0, min(1.0, float(op) / 100.0))
    return (q.blueF() * a, q.greenF() * a, q.redF() * a, a)


def _get_atlas(font_name, px_size, bold, sw, text, space_px):
    key = (font_name, px_size, bool(bold), int(sw), text, round(float(space_px), 2))
    hit = _ATLAS_CACHE.get(key)
    if hit is not None:
        _ATLAS_CACHE.move_to_end(key)
        return hit

    font = QFont(font_name)
    font.setPixelSize(px_size)
    font.setBold(bool(bold))
    if space_px:
        font.setLetterSpacing(QFont.AbsoluteSpacing, space_px)
    fm = QFontMetrics(font)
    lines = (text or " ").split("\n")
    pad = sw + 4
    base_w = max(1, max(fm.horizontalAdvance(l) for l in lines)) + 2 * pad
    base_h = fm.height() * len(lines) + 2 * pad

    # Collect unique clusters and measure each
    unique = {}
    glyphs = []
    H = fm.height()
    idx = 0
    for row, l in enumerate(lines):
        x0 = (base_w - fm.horizontalAdvance(l)) / 2.0 + pad
        y = fm.ascent() + row * H + pad
        done = ""
        for cl in textfx.clusters(l):
            x = x0 + fm.horizontalAdvance(done)
            done += cl
            if not cl.strip():
                continue
            cx = x + fm.horizontalAdvance(cl) / 2.0
            cy = y - fm.ascent() * 0.35
            if cl not in unique:
                gp = QPainterPath()
                gp.setFillRule(Qt.WindingFill)
                gp.addText(0, 0, font, cl)
                br = gp.boundingRect()
                m = sw + 3
                gx0 = br.left() - m
                gy0 = br.top() - m
                gw = max(2, int(math.ceil(br.width() + 2 * m)))
                gh = max(2, int(math.ceil(br.height() + 2 * m)))
                unique[cl] = (gp, gx0, gy0, gw, gh)
            _, gx0, gy0, gw, gh = unique[cl]
            glyphs.append((idx, row, cl, x, y, cx, cy, gx0, gy0, gw, gh))
            idx += 1

    # Pack unique clusters into a 2D atlas
    if not unique:
        atlas_arr = np.zeros((4, 4, 3), np.uint8)
        uvs = {}
    else:
        max_w = max(128, min(2048, sum(v[3] + 2 for v in unique.values())))
        ax, ay, row_h = 1, 1, 0
        placed = {}
        aw = 4
        for cl, (gp, gx0, gy0, gw, gh) in unique.items():
            if ax + gw + 1 > max_w:
                ax = 1
                ay += row_h + 1
                row_h = 0
            placed[cl] = (ax, ay, gw, gh, gp, gx0, gy0)
            ax += gw + 1
            aw = max(aw, ax)
            row_h = max(row_h, gh)
        ah = max(4, ay + row_h + 1)

        # Render fill (Red in RGB -> ch2 in ARGB32? We read ARGB32 directly!)
        img_fill = QImage(aw, ah, QImage.Format_Grayscale8)
        img_fill.fill(0)
        pf = QPainter(img_fill)
        pf.setRenderHint(QPainter.Antialiasing)
        for cl, (px, py, gw, gh, gp, gx0, gy0) in placed.items():
            pf.fillPath(gp.translated(px - gx0, py - gy0), Qt.white)
        pf.end()

        f_arr = np.frombuffer(img_fill.constBits(), np.uint8, count=img_fill.sizeInBytes()).reshape(ah, img_fill.bytesPerLine())[:, :aw]

        if sw > 0:
            img_st = QImage(aw, ah, QImage.Format_Grayscale8)
            img_st.fill(0)
            ps = QPainter(img_st)
            ps.setRenderHint(QPainter.Antialiasing)
            pen = QPen(Qt.white, sw * 2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
            for cl, (px, py, gw, gh, gp, gx0, gy0) in placed.items():
                ps.strokePath(gp.translated(px - gx0, py - gy0), pen)
            ps.end()
            s_arr = np.frombuffer(img_st.constBits(), np.uint8, count=img_st.sizeInBytes()).reshape(ah, img_st.bytesPerLine())[:, :aw]
        else:
            s_arr = np.zeros((ah, aw), np.uint8)

        # Pack into BGR uint8: B=fill (shader .r), G=stroke (shader .g)
        atlas_arr = np.zeros((ah, aw, 3), np.uint8)
        atlas_arr[..., 0] = f_arr
        atlas_arr[..., 1] = s_arr

        uvs = {}
        for cl, (px, py, gw, gh, _gp, _gx0, _gy0) in placed.items():
            uvs[cl] = (px / float(aw), py / float(ah), (px + gw) / float(aw), (py + gh) / float(ah))

    res = (atlas_arr, uvs, glyphs, base_w, base_h, fm.ascent(), H, [fm.horizontalAdvance(l) for l in lines], len(lines))
    _ATLAS_CACHE[key] = res
    while len(_ATLAS_CACHE) > _ATLAS_MAX:
        _ATLAS_CACHE.popitem(last=False)
    return res


def build_text_passes(c, q, pad_xy=(0, 0)):
    """pad_xy: extra empty border (x, y) around the text picture, for effects that draw outside the media."""
    bx, by = pad_xy
    """Build GPU glfx Pass list + extra atlas plane + output (w, h) for a text clip.
    Returns (passes, extra_planes, w, h) or None to fall back to CPU render_text.
    """
    q = max(0.05, float(q))
    px_size = max(1, int(c["fsize"] * q))
    sw = int(c["stroke"] * q)
    space_px = float(c.get("tspace", 0.0)) * q
    skew = float(c.get("tskew", 0.0))
    curve = float(c.get("tcurve", 0.0))
    fx = [(t, dict(p)) for t, p in c.get("tfx", ())]

    atlas_arr, uvs, glyphs, w, h, ascent, line_h, line_advs, n_lines = _get_atlas(
        c["font"], px_size, bool(c["bold"]), sw, c["text"], space_px
    )
    pad = sw + 4

    # Evaluate LETTER transforms on each glyph
    moves = [(t, p) for t, p in fx if t in textfx.LETTER]
    n_glyphs = len(glyphs)
    placed_glyphs = []
    min_x, min_y = 1e9, 1e9
    max_x, max_y = -1e9, -1e9

    for idx, row, cl, x, y, cx, cy, gx0, gy0, gw, gh in glyphs:
        dx = dy = rot = shear = 0.0
        sx = sy = 1.0
        hide = False
        cur_cx, cur_cy = cx, cy
        for typ, p in moves:
            m = textfx.LETTER[typ](idx, n_glyphs, p, line_h, random.Random("%s/%d" % (p.get("seed", 0), idx)))
            if m.get("hide"):
                hide = True
                break
            dx += m.get("dx", 0.0)
            dy += m.get("dy", 0.0)
            rot += m.get("rot", 0.0)
            shear += m.get("shear", 0.0)
            sx *= m.get("sx", 1.0)
            sy *= m.get("sy", 1.0)
        if hide:
            continue
        # Glyph quad center relative to (x, y) origin
        gcx = x + gx0 + gw * 0.5
        gcy = y + gy0 + gh * 0.5
        # Offset from cluster pivot (cx, cy)
        ox = gcx - cx
        oy = gcy - cy
        rad = math.radians(-rot)
        cs, sn = math.cos(rad), math.sin(rad)
        # Combined 2x2: rotate * scale * shear
        # For bounding box estimation
        hw, hh = gw * 0.5, gh * 0.5
        for kx in (-hw, hw):
            for ky in (-hh, hh):
                lx = ox + kx + shear * (oy + ky)
                ly = oy + ky
                rx = cx + dx + (lx * sx) * cs - (ly * sy) * sn
                ry = cy + dy + (lx * sx) * sn + (ly * sy) * cs
                if skew:
                    rx -= math.tan(math.radians(skew)) * ry
                min_x = min(min_x, rx); max_x = max(max_x, rx)
                min_y = min(min_y, ry); max_y = max(max_y, ry)
        placed_glyphs.append((cl, cx + dx, cy + dy, ox, oy, hw, hh, rot, sx, sy, shear))

    if not placed_glyphs:
        # Empty or all hidden (e.g. typewriter progress=0)
        ew, eh = max(2, w) + 2 * bx, max(2, h) + 2 * by
        return [Pass(_UNPREM_TEXT, {}, {"u_in": "in"}, "main", size=(ew, eh))], {}, ew, eh

    # Expand canvas for SHAPE / LETTER / skew / curve / Thai tall marks
    has_shape = bool(skew or curve or any(t in textfx.SHAPE or t in textfx.LETTER for t, _ in fx))
    shift_x, shift_y = 0.0, 0.0
    if has_shape:
        # Extra room for warps
        w_new = max(1, int(math.ceil(max_x - min_x))) + 2 * pad
        h_new = max(1, int(math.ceil(max_y - min_y))) + 2 * pad
        # Add warp expansion allowance
        for typ, p in fx:
            if typ in textfx.SHAPE:
                amt = abs(float(p.get("amount", 50.0))) / 100.0
                if typ in ("tx_melt", "tx_arch", "tx_wave", "tx_flag", "tx_rise", "tx_valley", "tx_zigzag", "tx_bulge"):
                    h_new = int(h_new * (1.0 + amt * 0.9))
                elif typ == "tx_stretch":
                    w_new = int(w_new * max(1.0, float(p.get("x", 100.0)) / 100.0))
                    h_new = int(h_new * max(1.0, float(p.get("y", 100.0)) / 100.0))
                elif typ == "tx_rotate":
                    diag = int(math.ceil(math.hypot(w_new, h_new)))
                    w_new = h_new = diag
        shift_x = (w_new - (max_x - min_x)) * 0.5 - min_x
        shift_y = (h_new - (max_y - min_y)) * 0.5 - min_y
        w, h = max(2, w_new), max(2, h_new)
    else:
        m = sw + 1
        gx = max(0, int(math.ceil(max(m - min_x, max_x + m - w))))
        gy = max(0, int(math.ceil(max(m - min_y, max_y + m - h))))
        if gx or gy:
            shift_x, shift_y = float(gx), float(gy)
            w += 2 * gx
            h += 2 * gy

    extra_m = textfx.margin(fx, q)
    if extra_m:
        shift_x += extra_m
        shift_y += extra_m
        w += 2 * extra_m
        h += 2 * extra_m

    w, h = max(2, int(w)), max(2, int(h))
    shift_x += bx; shift_y += by; w += 2 * bx; h += 2 * by

    # Build instanced quad buffer
    sh_tan = -math.tan(math.radians(skew)) if skew else 0.0
    inst = []
    for cl, pcx, pcy, ox, oy, hw, hh, rot, sx, sy, shear in placed_glyphs:
        u0, v0, u1, v1 = uvs[cl]
        rad = math.radians(-rot)
        cs, sn = math.cos(rad), math.sin(rad)
        # Apply global skew on top of letter transform
        a00 = cs * sx
        a01 = -sn * sy + sh_tan * (sn * sy)
        a10 = sn * sx
        a11 = cs * sy
        inst.append([
            pcx + shift_x + ox * sx * cs - oy * sy * sn,
            pcy + shift_y + ox * sx * sn + oy * sy * cs,
            hw, hh,
            u0, v0, u1, v1,
            a00, a01, a10, a11,
            shear, 0.0,
        ])
    vbo = np.array([0, 0, 1, 0, 0, 1, 1, 1], np.float32).tobytes()
    ibo = np.array(inst, np.float32).tobytes()

    passes = [
        Pass(_INST_FRAG, {}, {"u_atlas": "tx_atlas"}, "tx_raw", size=(w, h), dt="f2", geo={
            "vert": _INST_VERT, "mode": "TRIANGLE_STRIP",
            "vbo": vbo, "vfmt": ("2f", ("a_pos",)),
            "ibo": ibo, "ifmt": ("4f 4f 4f 2f", ("a_dst", "a_uv", "a_xf", "a_sh")),
            "count": len(inst), "clear": (0.0, 0.0, 0.0, 0.0), "blend": "over",
        })
    ]
    cur_mask = "tx_raw"

    # Pass 2: SHAPE warps + text_curve
    bx0 = min_x + shift_x
    by0 = min_y + shift_y
    bx1 = max_x + shift_x
    by1 = max_y + shift_y
    ctr = ((bx0 + bx1) * 0.5, (by0 + by1) * 0.5)
    bw_h = max(1.0, (bx1 - bx0) * 0.5)
    bh = max(1.0, by1 - by0)

    warp_idx = 0
    if curve:
        R = max(20.0, bw_h * 2.0) / math.radians(curve) if abs(curve) > 1e-3 else 1e6
        tgt = "tx_w0"
        passes.append(Pass(_WARP_FRAG, {
            "u_ctr": ctr, "u_wh": (bw_h, bh), "u_op": 0, "u_p0": R, "u_p1": 0.0, "u_p2": 0.0, "u_b0": 0, "u_b1": 0
        }, {"u_in": cur_mask}, tgt, size=(w, h), dt="f2"))
        cur_mask = tgt
        warp_idx += 1

    for typ, p in fx:
        op = _SHAPE_OPS.get(typ)
        if op is None:
            continue
        p0 = p1 = p2 = 0.0
        b0 = b1 = 0
        if typ in ("tx_arch", "tx_bulge", "tx_pinch", "tx_rise", "tx_valley", "tx_persp_top", "tx_persp_side", "tx_fisheye", "tx_melt"):
            p0 = float(p.get("amount", 50.0)) / 100.0
        elif typ == "tx_wave":
            p0 = float(p["amount"]) / 100.0; p1 = float(p["waves"]); p2 = math.radians(float(p["phase"]))
        elif typ == "tx_flag":
            p0 = float(p["amount"]) / 100.0; p1 = math.radians(float(p["phase"]))
        elif typ == "tx_twist":
            p0 = math.radians(float(p["angle"]))
        elif typ == "tx_zigzag":
            p0 = float(p["amount"]) / 100.0; p1 = float(p["waves"])
        elif typ == "tx_stretch":
            p0 = float(p["x"]) / 100.0; p1 = float(p["y"]) / 100.0
        elif typ == "tx_rotate":
            p0 = math.radians(float(p["angle"]))
        elif typ == "tx_vskew":
            p0 = math.tan(math.radians(float(p["angle"])))
        elif typ == "tx_mirror":
            b0 = int(bool(p.get("h"))); b1 = int(bool(p.get("v")))
        elif typ == "tx_rough":
            p0 = float(p["amount"]) / 100.0; p1 = float(p["seed"])
        tgt = f"tx_w{warp_idx}"
        passes.append(Pass(_WARP_FRAG, {
            "u_ctr": ctr, "u_wh": (bw_h, bh), "u_op": op, "u_p0": p0, "u_p1": p1, "u_p2": p2, "u_b0": b0, "u_b1": b1
        }, {"u_in": cur_mask}, tgt, size=(w, h), dt="f2"))
        cur_mask = tgt
        warp_idx += 1

    # Pass 3+: STYLE effects -> composite into premultiplied "tx_comp"
    on = {t[3:]: p for t, p in fx if t in textfx.STYLE}
    # Clear blank canvas for style composition
    passes.append(Pass(_BOX_FRAG if "box" in on else "void main() { o = vec4(0.0); }", {
        "u_rect": (bx0 - on["box"]["pad"] * q, by0 - on["box"]["pad"] * q, bx1 + on["box"]["pad"] * q, by1 + on["box"]["pad"] * q),
        "u_rad": float(on["box"]["round"]) * q,
        "u_col": _rgba_premul(on["box"]["color"], on["box"]["opacity"]),
    } if "box" in on else {}, {"u_in": "in"}, "tx_c", size=(w, h), dt="f2"))
    if "box" not in on:
        passes[-1] = Pass(_fs("void main() { o = vec4(0.0); }"), {}, {}, "tx_c", size=(w, h), dt="f2")

    def _off(s, d=None):
        a = math.radians(float(s.get("angle", 0.0)))
        dv = float(s.get("dist", 0.0)) * q if d is None else float(d)
        return (dv * math.sin(a), -dv * math.cos(a))

    if "long" in on:
        s = on["long"]
        d = float(s["dist"]) * q
        steps = max(1, min(64, int(d)))
        passes.append(Pass(_LONG_FRAG, {
            "u_off": _off(s, d), "u_steps": steps, "u_col": _rgba_premul(s["color"], s["opacity"])
        }, {"u_in": "tx_c", "u_mask": cur_mask}, "tx_c", size=(w, h), dt="f2"))

    if "shadow" in on:
        s = on["shadow"]
        sig = float(s["blur"]) * q
        if sig >= 0.5:
            gp, cur_sh, _ = gauss_chain(w, h, sig, sig, src=cur_mask, prefix="tx_shb", shrink=True)
            for p_g in gp:
                p_g.dt = "f2"
            passes.extend(gp)
        else:
            cur_sh = cur_mask
        passes.append(Pass(_SHADOW_FRAG, {
            "u_off": _off(s), "u_col": _rgba_premul(s["color"], s["opacity"])
        }, {"u_in": "tx_c", "u_sh": cur_sh}, "tx_c", size=(w, h), dt="f2"))

    for gname in ("glow", "neon"):
        if gname in on:
            s = on[gname]
            sig = max(0.5, float(s["blur"]) * q * 0.7)
            gp, cur_gl, _ = gauss_chain(w, h, sig, sig, src=cur_mask, prefix=f"tx_{gname}", shrink=True)
            for p_g in gp:
                p_g.dt = "f2"
            passes.extend(gp)
            passes.append(Pass(_GLOW_FRAG, {"u_col": _bgr(s["color"])}, {"u_in": "tx_c", "u_sh": cur_gl}, "tx_c", size=(w, h), dt="f2"))

    if "echo" in on:
        s = on["echo"]
        passes.append(Pass(_ECHO_FRAG, {
            "u_off": _off(s), "u_count": max(1, int(round(s["count"]))), "u_col": _bgr(s["color"])
        }, {"u_in": "tx_c", "u_mask": cur_mask}, "tx_c", size=(w, h), dt="f2"))

    if "extrude" in on:
        s = on["extrude"]
        d = max(1, int(float(s["dist"]) * q))
        passes.append(Pass(_EXTRUDE_FRAG, {
            "u_off": _off(s, d), "u_steps": min(60, d), "u_col": _bgr(s["color"])
        }, {"u_in": "tx_c", "u_mask": cur_mask}, "tx_c", size=(w, h), dt="f2"))

    if "rgb" in on:
        s = on["rgb"]
        passes.append(Pass(_RGB_FRAG, {"u_off": _off(s)}, {"u_in": "tx_c", "u_mask": cur_mask}, "tx_c", size=(w, h), dt="f2"))

    if "outline2" in on:
        s = on["outline2"]
        rad = max(1, int(round(sw + float(s["width"]) * q)))
        passes.append(Pass(_DILATE_FRAG, {"u_r": rad, "u_dir": (1.0, 0.0)}, {"u_in": cur_mask}, "tx_dlx", size=(w, h), dt="f2"))
        passes.append(Pass(_DILATE_FRAG, {"u_r": rad, "u_dir": (0.0, 1.0)}, {"u_in": "tx_dlx"}, "tx_dly", size=(w, h), dt="f2"))
        passes.append(Pass(_OUTLINE2_FRAG, {"u_col": _bgr(s["color"])}, {"u_in": "tx_c", "u_dl": "tx_dly"}, "tx_c", size=(w, h), dt="f2"))

    if "offline" in on:
        s = on["offline"]
        passes.append(Pass(_OFFLINE_FRAG, {
            "u_off": _off(s), "u_w": max(1.0, float(s["width"]) * q), "u_col": _bgr(s["color"])
        }, {"u_in": "tx_c", "u_mask": cur_mask}, "tx_c", size=(w, h), dt="f2"))

    # Fill + Stroke + Hollow + Gradient + Rainbow + Stripes + Dots
    grad_mode = 0
    gcol1 = gcol2 = (0.0, 0.0, 0.0)
    gdir = (1.0, 0.0)
    gr = 1.0
    rphase = 0.0
    if "hollow" in on:
        gcol1 = _bgr(on["hollow"]["color"])
    elif "rainbow" in on:
        s = on["rainbow"]
        grad_mode = 2
        a = math.radians(float(s["angle"]))
        gdir = (math.sin(a), -math.cos(a))
        gr = max(1.0, (abs(math.sin(a)) * (bx1 - bx0) + abs(math.cos(a)) * (by1 - by0)) * 0.5)
        rphase = float(s["phase"]) / 360.0
    elif "gradient" in on:
        s = on["gradient"]
        grad_mode = 1
        a = math.radians(float(s["angle"]))
        gdir = (math.sin(a), -math.cos(a))
        gr = max(1.0, (abs(math.sin(a)) * (bx1 - bx0) + abs(math.cos(a)) * (by1 - by0)) * 0.5)
        gcol1 = _bgr(s["color"])
        gcol2 = _bgr(s["color2"])

    tcol = _bgr("#ffffff" if "neon" in on else c["tcolor"])
    scol = _bgr(c["scolor"])
    pat_col = _bgr(on["stripes"]["color"]) if "stripes" in on else (_bgr(on["dots"]["color"]) if "dots" in on else (0.0, 0.0, 0.0))

    passes.append(Pass(_FILL_FRAG, {
        "u_tcol": tcol, "u_scol": scol, "u_gcol1": gcol1, "u_gcol2": gcol2, "u_pat_col": pat_col,
        "u_ctr": ctr, "u_gdir": gdir, "u_gr": gr, "u_rphase": rphase,
        "u_st_step": float(on["stripes"]["width"]) * q * 2.0 if "stripes" in on else 8.0,
        "u_st_ang": math.radians(float(on["stripes"]["angle"])) if "stripes" in on else 0.0,
        "u_dt_step": max(3.0, float(on["dots"]["width"]) * q) if "dots" in on else 8.0,
        "u_hollow": int("hollow" in on),
        "u_hw": max(1, int(round(float(on["hollow"]["width"]) * q * 0.5))) if "hollow" in on else 1,
        "u_grad_mode": grad_mode,
        "u_has_stripes": int("stripes" in on),
        "u_has_dots": int("dots" in on),
    }, {"u_in": "tx_c", "u_mask": cur_mask}, "tx_c", size=(w, h), dt="f2"))

    # Underline / Strikethrough
    bars = []
    cols = []
    for lname in ("underline", "strike"):
        if lname in on:
            s = on[lname]
            mid_x = ctr[0]
            for i, adv in enumerate(line_advs):
                base_y = (h - line_h * n_lines) * 0.5 + ascent + i * line_h
                y_bar = base_y + (float(s["dist"]) * q if lname == "underline" else -ascent * 0.32)
                bars.append((mid_x - adv * 0.5, y_bar, mid_x + adv * 0.5, y_bar + float(s["width"]) * q))
                cols.append(_bgr(s["color"]))
    if bars:
        bars = bars[:32]
        cols = cols[:32]
        n_bars = len(bars)
        while len(bars) < 32:
            bars.append((0.0, 0.0, 0.0, 0.0))
            cols.append((0.0, 0.0, 0.0))
        passes.append(Pass(_LINES_FRAG, {
            "u_n": n_bars, "u_bars": tuple(bars), "u_cols": tuple(cols)
        }, {"u_in": "tx_c"}, "tx_c", size=(w, h), dt="f2"))

    if "reflect" in on:
        s = on["reflect"]
        ref_y = by1 + float(s["gap"]) * q
        passes.append(Pass(_REFLECT_FRAG, {
            "u_ref_y": ref_y, "u_op": float(s["opacity"]) / 200.0
        }, {"u_in": "tx_c"}, "tx_c", size=(w, h), dt="f2"))

    # Final unpremultiply -> straight alpha "main"
    passes.append(Pass(_UNPREM_TEXT, {}, {"u_in": "tx_c"}, "main", size=(w, h)))
    return passes, {"tx_atlas": atlas_arr}, w, h
