uniform sampler2D u_l0, u_glow; uniform float u_gl; uniform vec3 u_gap;
void main() {
  float a0 = texture(u_in, v_uv).a;
  vec4 l0 = texture(u_l0, v_uv);
  vec3 gl = texture(u_glow, v_uv).rgb * u_gl;
  vec3 out_c = clamp(l0.rgb + gl + u_gap * (1.0 - l0.a), 0.0, 1.0);
  o = vec4(out_c, a0);
}
