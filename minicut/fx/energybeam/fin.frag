//#use blend
uniform sampler2D u_c, u_g1, u_g2; uniform vec3 u_col;
void main() {
  vec4 base = texture(u_in, v_uv);
  float core = texture(u_c, v_uv).r;
  float gl = texture(u_g1, v_uv).r * 2.5 + texture(u_g2, v_uv).r * 1.5;
  vec3 lay = clamp(gl * u_col + core * 0.9, 0.0, 1.5);
  o = blend_fx(base, lay, 1.0, 3, 1.0);
}
