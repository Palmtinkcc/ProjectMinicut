uniform sampler2D u_rb;
void main() {
  vec4 c = texture(u_in, v_uv);
  float rr = texture(u_rb, v_uv).b;
  o = vec4(c.r, c.g, rr, c.a);
}
