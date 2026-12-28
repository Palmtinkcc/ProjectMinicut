//#use sampling
uniform vec2 u_c; uniform float u_R, u_k, u_sgn, u_osc, u_gl, u_lt3;
vec3 _ring_col(float v) {
  vec3 c0 = vec3(0.0);
  vec3 c1 = vec3(0.0, 90.0, 255.0) / 255.0;
  vec3 c2 = vec3(192.0, 240.0, 255.0) / 255.0;
  return v < 0.4 ? mix(c0, c1, v / 0.4) : mix(c1, c2, (clamp(v, 0.4, 1.0) - 0.4) / 0.6);
}
void main() {
  vec2 xy = floor(gl_FragCoord.xy);
  vec2 d = xy - u_c;
  float r = length(d);
  float a = (d.x == 0.0 && d.y == 0.0) ? 0.0 : atan(d.y, d.x);
  float sw = u_k * (u_R / max(r, 1.0)) * 1.2 * u_sgn * u_osc;
  float rs = r * (1.0 + u_k * 1.2 * pow(u_R / max(r, u_R * 0.2), 2.0));
  vec2 s = u_c + vec2(cos(a + sw), sin(a + sw)) * rs;
  vec4 samp = bil(s);
  float hole = smoothstep(u_R * 0.28, u_R * 0.32, r);
  float ring = exp(-pow((r - u_R * 0.5) / (u_R * 0.07), 2.0)) * (0.6 + 0.4 * sin(a * 2.0 + u_lt3)) * u_gl;
  vec3 col = _ring_col(ring);
  float rm = ring > 0.02 ? clamp(ring * 1.5, 0.0, 1.0) : 0.0;
  o = vec4(clamp(samp.rgb * hole + col * rm, 0.0, 1.0), samp.a);
}
