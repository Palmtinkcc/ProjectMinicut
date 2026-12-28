uniform float u_thr;
void main() {
  vec4 c = texture(u_in, v_uv);
  float d = clamp((1.0 - lum(c.rgb) - u_thr) / max(1e-3, 1.0 - u_thr), 0.0, 1.0);
  o = vec4(d, 0.0, 0.0, 1.0);
}
