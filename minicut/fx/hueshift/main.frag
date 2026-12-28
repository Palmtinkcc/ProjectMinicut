uniform float u_hu, u_sa;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec3 hsv = bgr2hsv(c.rgb);
  hsv.x = fract(hsv.x + u_hu / 360.0);
  hsv.y = clamp(hsv.y * u_sa, 0.0, 1.0);
  o = vec4(hsv2bgr(hsv), c.a);
}
