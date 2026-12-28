uniform int u_bits; uniform float u_dith; uniform vec2 u_in_sz;
float _bayer(ivec2 p) {
  int i = (p.y & 3) * 4 + (p.x & 3);
  const float b[16] = float[16](
    0.0, 8.0, 2.0, 10.0,
    12.0, 4.0, 14.0, 6.0,
    3.0, 11.0, 1.0, 9.0,
    15.0, 7.0, 13.0, 5.0
  );
  return b[i] / 16.0 - 0.5;
}
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy);
  ivec2 sp = min(ivec2(floor(vec2(p) * u_in_sz / u_size)), ivec2(u_in_sz) - 1);
  vec4 c = texelFetch(u_in, sp, 0);
  vec3 f = c.rgb + _bayer(sp) * u_dith;
  vec3 q;
  if (u_bits == 4) {
    q = clamp(roundEven(f), 0.0, 1.0);
    float br = lum(f) > 0.55 ? 0.35 : 0.0;
    q = clamp(q * 0.65 + br * step(0.5, q), 0.0, 1.0);
  } else if (u_bits == 8) {
    vec3 lv = vec3(7.0, 7.0, 3.0);
    q = roundEven(clamp(f, 0.0, 1.0) * lv) / lv;
  } else {
    vec3 lv = vec3(31.0, 63.0, 31.0);
    q = roundEven(clamp(f, 0.0, 1.0) * lv) / lv;
  }
  o = vec4(q, c.a);
}
