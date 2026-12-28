uniform float u_fade, u_lift, u_wm, u_mina;
void main() {
  vec4 c = texture(u_in, v_uv);
  float g = lum(c.rgb);
  vec3 f = c.rgb * (1.0 - u_fade / 200.0) + vec3(g * (u_fade / 300.0));
  f = f * (1.0 - u_lift / 100.0 * 0.3) + u_lift / 100.0 * 0.12;
  f.b *= (1.0 + u_wm * 0.15);
  f.r *= (1.0 - u_wm * 0.15);
  o = vec4(clamp(f, 0.0, 1.0), max(c.a, u_mina));
}
