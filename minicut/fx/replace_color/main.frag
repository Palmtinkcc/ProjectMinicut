uniform float u_sh, u_tol, u_shalf; uniform vec3 u_dst;
void main() {
  vec4 c = texture(u_in, v_uv);
  vec3 hsv = bgr2hsv(c.rgb);
  float h180 = mod(floor(hsv.x * 180.0 + 0.5), 180.0);
  float dh = abs(h180 - u_sh);
  dh = min(dh, 180.0 - dh);
  float sel = clamp(1.0 - (dh - (u_tol - u_shalf)) / u_shalf, 0.0, 1.0);
  o = vec4(mix(c.rgb, u_dst, sel), c.a);
}
