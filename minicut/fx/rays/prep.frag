uniform float u_thr;
void main() {
  vec4 c = texture(u_in, v_uv);
  float m = clamp((lum(c.rgb) - u_thr) / max(1e-3, 1.0 - u_thr), 0.0, 1.0);
  o = vec4(c.rgb * (m * c.a), 1.0);
}
