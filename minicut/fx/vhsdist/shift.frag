//#use sampling
//#use noise
uniform float u_a, u_t, u_k, u_bw, u_pos; uniform int u_use_rn, u_seed; uniform float u_rn[512];
float _norm_y(int y) {
  float u1 = max(1e-6, n_rnd(ivec2(0, y), uint(u_seed)));
  float u2 = n_rnd(ivec2(1, y), uint(u_seed));
  return 0.6 + 0.5 * sqrt(-2.0 * log(u1)) * cos(6.28318530718 * u2);
}
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  float y = xy.y, h = u_in_sz.y, w = u_in_sz.x;
  float wob = sin(y * 0.045 + u_t * 3.0) * 0.5 + sin(y * 0.13 - u_t * 5.0) * 0.3;
  float low = pow(clamp((y / h - 0.65) / 0.35, 0.0, 1.0), 2.0);
  float band = clamp(1.0 - abs(y / h - u_pos) / u_bw, 0.0, 1.0);
  float rn = u_use_rn == 1 ? u_rn[int(y)] : _norm_y(int(y));
  float sh = (wob * w * 0.004 + (low * 18.0 + band * 40.0) * rn) * u_a * u_k;
  o = bil(vec2(fmodp(xy.x - sh, w), y));
}
