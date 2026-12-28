uniform uint u_lut[192];
float _lut(int idx, int ch) {
  int k = idx * 3 + ch;
  uint w = u_lut[k >> 2];
  return float((w >> uint((k & 3) * 8)) & 255u) / 255.0;
}
void main() {
  vec4 c = texture(u_in, v_uv);
  ivec3 idx = clamp(ivec3(floor(c.rgb * 255.0 + 0.5)), 0, 255);
  o = vec4(_lut(idx.r, 0), _lut(idx.g, 1), _lut(idx.b, 2), c.a);
}
