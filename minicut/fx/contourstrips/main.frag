//#use sampling
uniform float u_n, u_l0, u_a; uniform vec3 u_c1, u_c2, u_c3;
void main() {
  vec4 c = texture(u_in, v_uv);
  float L = lum(c.rgb);
  float band = floor(L * u_n) / u_n;
  float edge = abs(fmodp(L * u_n, 1.0) - 0.5) * 2.0;
  float line = smoothstep(u_l0, 1.0, edge);
  vec3 col = band < 0.5 ? mix(u_c1, u_c2, band * 2.0) : mix(u_c2, u_c3, (band - 0.5) * 2.0);
  vec3 out_c = col * (1.0 - line * 0.5) + line * u_c1 * 0.2;
  o = vec4(clamp(mix(c.rgb, out_c, u_a), 0.0, 1.0), c.a);
}
