//#use sampling
uniform float u_pr, u_s3; uniform int u_nc; uniform float u_col[512]; uniform ivec2 u_org, u_msz;
float _cw(float x) {
  float a = abs(x);
  if (a <= 1.0) return 1.25 * a * a * a - 2.25 * a * a + 1.0;
  if (a < 2.0) return -0.75 * a * a * a + 3.75 * a * a - 6.0 * a + 3.0;
  return 0.0;
}
float _col(float x) {
  float u = (x + 0.5) * float(u_nc) / float(u_msz.x) - 0.5;
  int b = int(floor(u));
  float f = u - float(b);
  float v = 0.0;
  for (int i = -1; i <= 2; i++) {
    int idx = clamp(b + i, 0, min(511, u_nc - 1));
    v += u_col[idx] * _cw(f - float(i));
  }
  return clamp(v, 0.0, 1.0);
}
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 r = xy - vec2(u_org);
  float col = _col(clamp(r.x, 0.0, float(u_msz.x) - 1.0));
  float drip = (0.3 + col * 0.7) * u_pr * float(u_msz.y) * 1.3 * (1.0 + 0.3 * sin(r.x / u_s3));
  float ysrc = xy.y - drip * (0.4 + 0.6 * max(0.0, r.y / float(u_msz.y)));
  o = bil_clear(vec2(xy.x, ysrc));
}
