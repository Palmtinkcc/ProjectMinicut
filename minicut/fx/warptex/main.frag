//#use sampling
//#use noise
//#use blend
uniform float u_s, u_t, u_wp, u_op; uniform int u_str, u_seed, u_mode; uniform vec3 u_c1, u_c2;
void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  uint sd = uint(u_seed);
  float wx = (n_fbm(xy, u_s * 3.0, sd, u_t, 3) - 0.5) * u_wp;
  float wy = (n_fbm(xy, u_s * 3.0, sd + 7u, u_t, 3) - 0.5) * u_wp;
  float u = (xy.x + wx) / u_s;
  float v = (xy.y + wy) / u_s;
  float m = u_str == 1 ? (sin(u * 6.28318530718) > 0.0 ? 1.0 : 0.0) : fmodp(floor(u) + floor(v), 2.0);
  o = blend_fx(base, mix(u_c1, u_c2, m), 1.0, u_mode, u_op);
}
