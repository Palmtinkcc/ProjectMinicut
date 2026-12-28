//#use noise
uniform int u_nd, u_ns, u_nh, u_seed; uniform float u_sz, u_k;
float _seg(vec2 p, vec2 a, vec2 b) {
  vec2 ab = b - a;
  float l2 = dot(ab, ab);
  float t = l2 > 1e-6 ? clamp(dot(p - a, ab) / l2, 0.0, 1.0) : 0.0;
  return length(p - (a + ab * t));
}
void main() {
  vec4 c = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  uint sd = uint(u_seed);
  float cv = 0.0, dk = 0.0;
  for (int i = 0; i < u_nd; i++) {
    vec2 dp = vec2(n_rnd(ivec2(i, 0), sd) * u_size.x, n_rnd(ivec2(i, 1), sd) * u_size.y);
    float rad = max(1.0, floor(max(1.0, (0.6 + 2.0 * n_rnd(ivec2(i, 2), sd)) * u_sz * u_k)));
    float m = clamp(rad + 0.5 - length(xy - dp), 0.0, 1.0);
    if (n_rnd(ivec2(i, 3), sd) < 0.7) cv = max(cv, m);
    else dk = max(dk, m);
  }
  for (int i = 0; i < u_ns; i++) {
    float x = n_rnd(ivec2(i, 10), sd) * u_size.x;
    float y0 = n_rnd(ivec2(i, 11), sd) * u_size.y * 0.5;
    float y1 = (0.5 + 0.5 * n_rnd(ivec2(i, 12), sd)) * u_size.y;
    float u1 = max(1e-6, n_rnd(ivec2(i, 13), sd));
    float u2 = n_rnd(ivec2(i, 14), sd);
    float dx = sqrt(-2.0 * log(u1)) * cos(6.28318530718 * u2) * 3.0;
    float m = clamp(1.0 - _seg(xy, vec2(x, y0), vec2(x + dx, y1)), 0.0, 1.0) * 0.7;
    cv = max(cv, m);
  }
  for (int i = 0; i < u_nh; i++) {
    vec2 pt = vec2(n_rnd(ivec2(i, 20), sd) * u_size.x, n_rnd(ivec2(i, 21), sd) * u_size.y);
    for (int s = 0; s < 5; s++) {
      float u1 = max(1e-6, n_rnd(ivec2(i * 6 + s, 22), sd));
      float u2 = n_rnd(ivec2(i * 6 + s, 23), sd);
      float u3 = max(1e-6, n_rnd(ivec2(i * 6 + s, 24), sd));
      float u4 = n_rnd(ivec2(i * 6 + s, 25), sd);
      vec2 nxt = pt + vec2(sqrt(-2.0 * log(u1)) * cos(6.28318530718 * u2) * 3.0,
                           sqrt(-2.0 * log(u3)) * cos(6.28318530718 * u4) * 3.0);
      dk = max(dk, clamp(1.0 - _seg(xy, pt, nxt), 0.0, 1.0) * 0.8);
      pt = nxt;
    }
  }
  vec3 f = c.rgb * (1.0 - dk * 0.85) + cv * 0.9;
  o = vec4(clamp(f, 0.0, 1.0), c.a);
}
