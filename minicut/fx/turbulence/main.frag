//#use noise
//#use blend
uniform float u_s, u_t, u_sharp, u_fade, u_op; uniform int u_seed, u_mode; uniform vec3 u_c1, u_c2, u_c3;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  uint sd = uint(u_seed);
  float f = 0.0, amp = 1.0, tot = 0.0;
  float sc = u_s;
  for (int o = 0; o < 5; o++) {
    float n = n_value2(xy, sc, sc, sd + uint(o) * 13u, u_t * (1.0 + float(o) * 0.3));
    f += amp * abs(n - 0.5) * 2.0;
    tot += amp;
    amp *= 0.55;
    sc *= 0.5;
  }
  f = pow(clamp(1.0 - f / tot * 1.6, 0.0, 1.0), u_sharp);
  f *= (1.0 - (xy.y / u_size.y) * u_fade);
  vec3 col = f < 0.5 ? mix(u_c1, u_c2, f * 2.0) : mix(u_c2, u_c3, (f - 0.5) * 2.0);
  o = blend_fx(base, col, clamp(f * 1.4, 0.0, 1.0), u_mode, u_op);
}
