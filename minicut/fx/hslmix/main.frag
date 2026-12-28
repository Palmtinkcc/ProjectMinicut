uniform vec3 u_b0, u_b1, u_b2, u_b3, u_b4, u_b5;
void _accum(float h, float ctr, vec3 b, inout vec3 d) {
  float dist = abs(mod(h - ctr + 0.5, 1.0) - 0.5);
  d += clamp(1.0 - dist * 6.0, 0.0, 1.0) * b;
}
void main() {
  vec4 c = texture(u_in, v_uv);
  vec3 hsv = bgr2hsv(c.rgb);
  vec3 d = vec3(0.0);
  _accum(hsv.x, 0.0 / 6.0, u_b0, d);
  _accum(hsv.x, 1.0 / 6.0, u_b1, d);
  _accum(hsv.x, 2.0 / 6.0, u_b2, d);
  _accum(hsv.x, 3.0 / 6.0, u_b3, d);
  _accum(hsv.x, 4.0 / 6.0, u_b4, d);
  _accum(hsv.x, 5.0 / 6.0, u_b5, d);
  hsv.x = fract(hsv.x + d.x);
  hsv.y = clamp(hsv.y * (1.0 + d.y), 0.0, 1.0);
  hsv.z = clamp(hsv.z * (1.0 + d.z), 0.0, 1.0);
  o = vec4(hsv2bgr(hsv), c.a);
}
