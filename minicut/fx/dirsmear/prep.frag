uniform float u_thr; uniform int u_ob;
void main() {
  vec4 c = texture(u_in, v_uv);
  if (u_ob == 1) {
    float L = lum(c.rgb);
    float m = clamp((L - u_thr) / max(0.01, 1.0 - u_thr), 0.0, 1.0);
    o = vec4(c.rgb * m, 1.0);
  } else {
    o = vec4(c.rgb, 1.0);
  }
}
