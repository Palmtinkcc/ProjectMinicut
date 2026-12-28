void main() {
  vec4 c = texture(u_in, v_uv);
  o = vec4(clamp(c.rgb - 0.6, 0.0, 1.0), 1.0);
}
