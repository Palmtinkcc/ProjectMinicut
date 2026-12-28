//#use noise
//#use blend
uniform float u_a, u_s6, u_s04, u_con; uniform int u_sc, u_seed, u_mode; uniform vec3 u_col;
float _seg(vec2 p, vec2 a, vec2 b) {
  vec2 ab = b - a;
  float l2 = dot(ab, ab);
  float t = l2 > 1e-6 ? clamp(dot(p - a, ab) / l2, 0.0, 1.0) : 0.0;
  return length(p - (a + ab * t));
}
void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  uint sd = uint(u_seed);
  float f = n_fbm(xy, u_s6, sd, 0.0, 5) * 0.6 + n_value2(xy, u_s04, u_s04, sd + 3u, 0.0) * 0.4;
  f = clamp((f - 0.5) * u_con + 0.5, 0.0, 1.0);
  float sc = 0.0;
  for (int i = 0; i < u_sc; i++) {
    vec2 a = vec2(n_rnd(ivec2(i, 0), sd) * u_size.x, n_rnd(ivec2(i, 1), sd) * u_size.y);
    float u1 = max(1e-6, n_rnd(ivec2(i, 2), sd));
    float u2 = n_rnd(ivec2(i, 3), sd);
    float u3 = max(1e-6, n_rnd(ivec2(i, 4), sd));
    float u4 = n_rnd(ivec2(i, 5), sd);
    vec2 d = vec2(sqrt(-2.0 * log(u1)) * cos(6.28318530718 * u2) * u_size.x * 0.2,
                  sqrt(-2.0 * log(u3)) * cos(6.28318530718 * u4) * u_size.y * 0.2);
    float dist = _seg(xy, a, a + d);
    sc = max(sc, clamp(1.0 - dist, 0.0, 1.0));
  }
  float m = clamp(f + sc * 0.6, 0.0, 1.0);
  o = blend_fx(base, u_col, m * u_a, u_mode, 1.0);
}
