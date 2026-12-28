//#use sampling
uniform float u_sp, u_wave, u_freq, u_thick, u_aa, u_phase;
uniform int u_n, u_inv, u_col_lines;
uniform vec3 u_ink, u_paper;

void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  int idx = clamp(int(round(xy.y / u_sp - 0.5)), 0, u_n - 1);
  float band_h = u_in_sz.y / float(u_n);
  float y0 = (float(idx) + 0.25) * band_h;
  float y1 = (float(idx) + 0.50) * band_h;
  float y2 = (float(idx) + 0.75) * band_h;
  float L = (lum(bil_rep(vec2(xy.x, y0)).rgb)
           + lum(bil_rep(vec2(xy.x, y1)).rgb)
           + lum(bil_rep(vec2(xy.x, y2)).rgb)) / 3.0;
  float lv = (u_inv != 0) ? (1.0 - L) : L;
  float amp = u_sp * 0.48 * u_wave * lv;
  float cyl = (float(idx) + 0.5) * u_sp + amp * sin(xy.x / u_freq * 6.28318530718 + u_phase);
  float d = abs(xy.y - cyl);
  float m = clamp((u_thick - d) / u_aa + 0.5, 0.0, 1.0);
  vec4 src = fetch_rep(ivec2(xy));
  vec3 col = (u_col_lines != 0) ? src.rgb : u_ink;
  o = vec4(mix(u_paper, col, m), src.a);
}
