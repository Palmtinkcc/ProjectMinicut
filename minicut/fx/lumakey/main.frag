uniform int u_mode, u_inv; uniform vec3 u_col; uniform float u_tol, u_low, u_high, u_soft;
void main() {
  vec4 c = texture(u_in, v_uv);
  float k;
  if (u_mode == 1) {
    float d = length(c.rgb - u_col) / 1.732;
    float m = smoothstep(u_tol, u_tol + u_soft, d);
    k = u_inv == 1 ? 1.0 - m : m;
  } else {
    float L = lum(c.rgb);
    float m = smoothstep(u_low, u_low + u_soft, L) * (1.0 - smoothstep(u_high, u_high + u_soft, L));
    k = u_inv == 1 ? m : 1.0 - m;
  }
  o = vec4(c.rgb, c.a * k);
}
