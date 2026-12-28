uniform sampler2D u_er; uniform float u_a; uniform vec3 u_col;
void main() {
  vec4 c = texture(u_in, v_uv);
  float inner = clamp(clamp(c.a - texture(u_er, v_uv).r, 0.0, 1.0) * u_a * 2.0, 0.0, 1.0);
  o = vec4(clamp(c.rgb + inner * u_col, 0.0, 1.0), c.a);
}
