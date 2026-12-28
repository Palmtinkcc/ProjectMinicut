//#use noise
//#use blend
uniform float u_s, u_t, u_lv, u_w, u_op; uniform int u_seed, u_mode; uniform vec3 u_c1, u_c2;
void main() {
  vec4 base = texture(u_in, v_uv);
  float f = n_fbm(floor(gl_FragCoord.xy), u_s, uint(u_seed), u_t, 3);
  float v = abs(sin(f * 3.14159265359 * u_lv));
  float line = 1.0 - smoothstep(0.0, u_w, v);
  o = blend_fx(base, mix(u_c1, u_c2, line), 1.0, u_mode, u_op);
}
