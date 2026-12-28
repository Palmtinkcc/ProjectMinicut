//#use noise
//#use blend
uniform float u_s, u_t, u_warp, u_op; uniform int u_seed, u_mode; uniform vec3 u_c1, u_c2, u_c3;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  uint sd = uint(u_seed);
  float q0 = n_fbm(xy, u_s, sd, u_t * 0.5, 3);
  float q1 = n_fbm(xy, u_s, sd + 5u, u_t * 0.5, 3);
  float f = n_fbm(xy, u_s * 0.7, sd + 11u, u_t * 0.3 + 1.5, 3);
  f = f * 0.6 + q0 * 0.25 + q1 * 0.25 + (q0 - 0.5) * u_warp;
  f = clamp((f - 0.5) * 3.0 + 0.5, 0.0, 1.0);
  vec3 col = f < 0.5 ? mix(u_c1, u_c2, f * 2.0) : mix(u_c2, u_c3, (f - 0.5) * 2.0);
  o = blend_fx(base, col, 1.0, u_mode, u_op);
}
