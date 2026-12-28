void main() {
  vec4 c = texture(u_in, v_uv);
  o = vec4(lum(c.rgb), 0.0, 0.0, 1.0);
}
