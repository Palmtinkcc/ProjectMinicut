uniform sampler2D u_gl; uniform float u_a; uniform vec3 u_col;
void main() {
  vec4 c = texture(u_in, v_uv);
  float g = clamp(texture(u_gl, v_uv).r * 3.0, 0.0, 1.0) * u_a;
  o = vec4(mix(c.rgb, u_col, g), c.a);
}
