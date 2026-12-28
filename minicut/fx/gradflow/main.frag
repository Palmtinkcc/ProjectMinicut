//#use noise
//#use blend
uniform float u_rh, u_s, u_t, u_warp, u_op;
uniform vec2 u_dir;
uniform int u_seed, u_mode;
uniform vec3 u_c1, u_c2, u_c3;

void main() {
  vec4 base = texture(u_in, v_uv);
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 nxy = (xy - u_size * 0.5) / u_rh;
  float wp = (n_fbm(xy, u_s, uint(u_seed), u_t * 0.4, 3) - 0.5) * u_warp;
  float v = 0.5 + 0.5 * sin(dot(nxy, u_dir) + wp * 6.0 + u_t);
  vec3 col = v < 0.5 ? mix(u_c1, u_c2, v * 2.0) : mix(u_c2, u_c3, (v - 0.5) * 2.0);
  o = blend_fx(base, col, 1.0, u_mode, u_op);
}
