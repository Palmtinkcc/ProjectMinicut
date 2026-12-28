uniform sampler2D u_core, u_g1, u_g2; uniform vec3 u_col; uniform float u_dim;
void main() {
  vec4 c = texture(u_in, v_uv);
  float core = texture(u_core, v_uv).r;
  float gl = texture(u_g1, v_uv).r * 2.2 + texture(u_g2, v_uv).r * 1.4;
  vec3 f = c.rgb * (1.0 - u_dim) + gl * u_col + vec3(core * 0.7);
  o = vec4(clamp(f, 0.0, 1.0), c.a);
}
