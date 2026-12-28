//#use noise
//#use blend
uniform float u_s, u_t, u_fl, u_op;
uniform int u_seed, u_mode;
uniform vec3 u_c1, u_c2, u_c3;

void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  uint sd = uint(u_seed);
  float f = n_value2(xy, u_s * 8.0, u_s * 0.15 + 2.0, sd, u_t) * 0.6
          + n_value2(xy, u_s * 3.0, u_s * 0.1 + 2.0, sd + 3u, u_t * 1.5) * 0.4;
  float v = clamp(f * u_fl, 0.0, 1.0);
  vec3 col = v < 0.5 ? mix(u_c1, u_c2, v * 2.0) : mix(u_c2, u_c3, (v - 0.5) * 2.0);
  o = blend_fx(base, col, 1.0, u_mode, u_op);
}
